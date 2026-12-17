"""Local evidence collection. Paths are fixed and never taken from configuration."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import tomllib
from urllib.parse import urlsplit

from . import __version__

# Path, profile, artifact kind. Only configs receive semantic analysis.
TARGETS = (
    (".claude.json", "Claude Code", "config"),
    (".claude/settings.json", "Claude Code", "config"),
    (".claude/settings.local.json", "Claude Code", "config"),
    (".claude/CLAUDE.md", "Claude Code", "instructions"),
    ("CLAUDE.md", "Claude Code", "instructions"),
    (".mcp.json", "Shared", "config"),
    (".codex/config.toml", "Codex", "config"),
    (".codex/AGENTS.md", "Codex", "instructions"),
    ("AGENTS.md", "Shared", "instructions"),
    (".openclaw/openclaw.json", "OpenClaw", "config"),
    (".openclaw/workspace/AGENTS.md", "OpenClaw", "instructions"),
    (".openclaw/workspace/SOUL.md", "OpenClaw", "instructions"),
    (".openclaw/workspace/MEMORY.md", "OpenClaw", "memory"),
)
SKILLS = {
    ".agents/skills": "Shared",
    ".claude/skills": "Claude Code",
    ".codex/skills": "Codex",
    ".openclaw/skills": "OpenClaw",
    ".openclaw/workspace/skills": "OpenClaw",
}
MAX_FILE = 2**20
MAX_TOTAL = 16 * MAX_FILE
MAX_CHILDREN = 512


def _check(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise OSError("link")
    return info


def _probe(root, relative, directory=False):
    path = root
    for part in relative.split("/"):
        path = path / part
        info = _check(path)
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode):
        raise OSError("unexpected file type")
    return path, info


def _read(path, before):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "rb") as stream:
        if not os.path.samestat(before, os.fstat(fd)):
            raise OSError("replaced")
        data = stream.read(before.st_size + 1)
        if len(data) != before.st_size or os.fstat(fd).st_mtime_ns != before.st_mtime_ns:
            raise OSError("modified")
        return data


def _config(data, toml):
    text = data.decode("utf-8-sig")
    obj = tomllib.loads(text) if toml else json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("expected object")
    servers = obj.get("mcp_servers" if toml else "mcpServers", {})
    hooks = obj.get("hooks", {})
    if not isinstance(servers, dict) or not isinstance(hooks, dict):
        raise ValueError("unknown layout")
    counts = {"servers": len(servers), "local_commands": 0, "remote_urls": 0,
              "hook_groups": len(hooks), "inline_headers": 0, "plain_http": 0}
    for server in servers.values():
        if not isinstance(server, dict):
            raise ValueError("unknown server layout")
        if server.get("command"):
            counts["local_commands"] += 1
        if server.get("headers") or server.get("http_headers"):
            counts["inline_headers"] += 1
        url = server.get("url")
        if url:
            if not isinstance(url, str):
                raise ValueError("unknown URL format")
            counts["remote_urls"] += 1
            counts["plain_http"] += int(urlsplit(url).scheme.lower() == "http")
    return counts


def scan(root: Path):
    """Read one stable home or project snapshot, returning JSON-compatible data."""
    try:
        if not stat.S_ISDIR(_check(root).st_mode):
            raise OSError
    except OSError:
        raise ValueError("Use an accessible directory, not a link.") from None
    targets = list(TARGETS)
    gaps, records = {}, []
    for folder, profile in SKILLS.items():
        try:
            path, _ = _probe(root, folder, directory=True)
            with os.scandir(path) as children:
                for i, child in enumerate(children):
                    if i >= MAX_CHILDREN:
                        raise ValueError("Skill directory limit exceeded (512 entries).")
                    if child.is_file(follow_symlinks=False):
                        continue
                    targets.append((f"{folder}/{child.name}/SKILL.md", profile, "skill"))
        except FileNotFoundError:
            continue
        except OSError:
            gaps[folder] = "unreadable directory or link"
    budget = MAX_TOTAL
    for rel, profile, kind in sorted(targets):
        try:
            path, info = _probe(root, rel)
            if info.st_size > min(MAX_FILE, budget):
                gaps[rel] = "size limit"
                continue
            budget -= info.st_size
            data = _read(path, info)
            modified = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()
        except FileNotFoundError:
            continue
        except (OSError, ValueError, OverflowError):
            gaps[rel] = "unreadable, changed, special file or link"
            continue
        record = dict(path=rel, profile=profile, kind=kind, modified_utc=modified,
                      bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if kind == "config":
            try:
                record["config"] = _config(data, rel.endswith(".toml"))
            except (ValueError, RecursionError, OverflowError):
                gaps[rel] = "configuration could not be parsed"
        records.append(record)
    records.sort(key=lambda f: f["modified_utc"], reverse=True)
    totals = {k: sum(r.get("config", {}).get(k, 0) for r in records)
              for k in ("servers", "local_commands", "remote_urls", "hook_groups",
                        "inline_headers", "plain_http")}
    totals.update(files=len(records), skills=sum(r["kind"] == "skill" for r in records))
    return {"version": __version__, "totals": totals, "timeline": records, "gaps": gaps}


def compare(previous, current):
    """Do not call an absent file removed if either inventory has blind spots."""
    old, new = ({r["path"]: r["sha256"] for r in report["timeline"]}
                for report in (previous, current))
    return {
        "added" if not previous["gaps"] else "only in current": sorted(new.keys() - old.keys()),
        "modified": sorted(k for k in old.keys() & new.keys() if old[k] != new[k]),
        "removed" if not current["gaps"] else "only in previous": sorted(old.keys() - new.keys()),
    }
