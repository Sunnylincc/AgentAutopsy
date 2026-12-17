import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentautopsy.audit import compare, scan
from agentautopsy.cli import main

DEMO = Path(__file__).resolve().parents[1] / "examples"


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, text="sample"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def cli(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(list(map(str, args))), code)
        return out.getvalue()

    def test_demo(self):
        data = json.loads(self.cli("diff", DEMO / "before", DEMO / "after", "--format", "json"))
        self.assertEqual(data["totals"]["servers"], 3)
        self.assertEqual(data["totals"]["hook_groups"], 1)
        self.assertEqual(data["totals"]["plain_http"], 1)
        self.assertEqual(data["changes"]["added"], [".mcp.json"])
        self.assertEqual(data["changes"]["removed"], ["AGENTS.md"])
        self.assertEqual(len(data["changes"]["modified"]), 3)

    def test_empty(self):
        self.assertIn("No matching artifacts", self.cli("scan", self.root))

    def test_wrong_root(self):
        self.cli("scan", self.root / "absent", code=2)

    def test_paths_only(self):
        self.write(".claude/history.jsonl")
        self.write(".codex/auth.json")
        self.write(".agents/skills/demo/script.py")
        self.assertEqual(scan(self.root)["timeline"], [])

    def test_no_raw_values(self):
        self.write(".mcp.json", '{"mcpServers":{"PRIVATE":{"url":"https://PRIVATE.invalid",'
                   '"command":"PRIVATE","headers":{"Authorization":"PRIVATE"}}}}')
        self.write(".openclaw/workspace/MEMORY.md", "PRIVATE")
        for fmt in ("json", "html", "text"):
            result = self.cli("scan", self.root, "--format", fmt)
            self.assertNotIn("PRIVATE", result)
            self.assertNotIn(str(self.root), result)

    def test_redaction_in_diff(self):
        self.write(".claude/skills/private-name/SKILL.md")
        output = self.cli("diff", DEMO / "before", self.root, "--redact", "--format", "json")
        self.assertNotIn("private-name", output)
        self.assertNotIn("sha256", output)
        self.assertIn("skill-001", output)

    def test_escape(self):
        self.write(".agents/skills/<script>/SKILL.md")
        report = self.cli("scan", self.root, "--format", "html")
        self.assertNotIn("<script>", report)
        self.assertIn("&lt;script&gt;", report)
        self.assertIn("default-src 'none'", report)

    def test_unsupported_config(self):
        for content in ("bad PRIVATE", "[]", '{"mcpServers":1}', '{"mcpServers":{"x":0}}'):
            self.write(".mcp.json", content)
            output = self.cli("scan", self.root, code=3)
            self.assertIn("INCOMPLETE", output)
            self.assertNotIn("PRIVATE", output)

    def test_size_limits(self):
        self.write("AGENTS.md", "abc")
        for limit in ("MAX_FILE", "MAX_TOTAL"):
            with patch("agentautopsy.audit." + limit, 2):
                self.assertIn("size limit", self.cli("scan", self.root, code=3))

    def test_directory_link(self):
        self.write("outside/config.toml", "")
        try:
            (self.root / ".codex").symlink_to(self.root / "outside", target_is_directory=True)
        except OSError:
            self.skipTest("no symlink support")
        self.assertFalse(scan(self.root)["timeline"])
        self.cli("scan", self.root, code=3)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no FIFO")
    def test_fifo(self):
        os.mkfifo(self.root / "CLAUDE.md")
        self.cli("scan", self.root, code=3)

    def test_timeline_and_hash(self):
        p = self.write("AGENTS.md")
        self.write("CLAUDE.md")
        initial = scan(self.root)
        os.utime(p, (1000, 1000))
        now = scan(self.root)
        self.assertEqual(now["timeline"][-1]["path"], "AGENTS.md")
        self.assertFalse(compare(initial, now)["modified"])
        p.write_text("change")
        self.assertEqual(compare(initial, scan(self.root))["modified"], ["AGENTS.md"])

    def test_incomplete_diff(self):
        self.write("AGENTS.md")
        before = scan(self.root)
        with patch("agentautopsy.audit.MAX_TOTAL", 0):
            self.assertNotIn("removed", compare(before, scan(self.root)))

    def test_avoids_execution_and_network(self):
        with patch("subprocess.Popen", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError):
            self.cli("scan", DEMO / "after")
