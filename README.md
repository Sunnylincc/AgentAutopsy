# AgentAutopsy

**What changed in your AI agent setup?** Inventory selected local files, see when they changed and compare two copies of a home or project directory. Runs offline on Python 3.11+ with no runtime dependencies.

[中文说明](README.zh-CN.md) · [Sample HTML report](examples/report.html) · [Coverage and privacy](#coverage-and-privacy) · [MIT](LICENSE)

## Try the included case

Run these commands in a trusted location. No agents, accounts or API keys are required.

```sh
git clone https://github.com/Sunnylincc/AgentAutopsy.git
cd AgentAutopsy
python -m agentautopsy diff examples/before examples/after
python -m agentautopsy diff examples/before examples/after --format html --redact > report.html
```

Open `report.html` locally. The fictional workspace gained a server configuration, changed a memory file and lost an instruction file. Here is the short version of the report.

| Change | Evidence | What to review |
| --- | --- | --- |
| Added | `.mcp.json` | An MCP entry has header settings. Check how values are supplied. |
| Modified | `.claude/settings.json` | Inspect the hook group and its trigger. |
| Modified | `.codex/config.toml` | Check whether the HTTP endpoint is trusted. |
| Modified | `.openclaw/workspace/MEMORY.md` | Compare the memory files privately. |
| Removed | `AGENTS.md` | Confirm the removal was intentional. |

**A modified file does not identify who changed it.** A configured tool may be disabled or unused. This report cannot establish execution, data transfer or malicious intent.

## Review your own setup

Run from this trusted checkout. Supply the directory **containing** the agent folders. A project scan and a home scan cover different files. On PowerShell and Unix shells, `$HOME` refers to your home directory.

```sh
python -m agentautopsy scan "$HOME" --redact
python -m agentautopsy scan /path/to/project --format json > inventory.json
python -m agentautopsy diff /path/to/older-copy /path/to/newer-copy --format html > changes.html
```

Optional installation in a virtual environment with `python -m pip install .` adds the `agentautopsy` command. Building may fetch setuptools. Keep reports outside both input trees.

- **scan** lists detected artifacts in descending modification time (UTC), with counts and contextual review prompts. JSON includes SHA-256 file fingerprints by default.
- **diff** compares two directory trees by relative path and content hash. It ignores timestamp-only changes. The timeline describes the current tree. Either tree can have coverage gaps.
- **--redact** replaces skill names with report-local aliases and omits hashes. Sizes, timestamps and profile types remain. Review reports before sharing.
- Exit **0** means the selected checks finished, even if there are review prompts. **2** indicates invalid input or an entry limit. **3** signals gaps, including skipped files or unparsed configurations.

## Coverage and privacy

| Profile | Selected locations relative to the input root |
| --- | --- |
| Claude Code | `.claude.json`, `.claude/settings{,.local}.json`, `.claude/CLAUDE.md`, `CLAUDE.md`, `.claude/skills` |
| Codex | `.codex/config.toml`, `.codex/AGENTS.md`, `.codex/skills` |
| OpenClaw | `.openclaw/openclaw.json`, `.openclaw/skills`, workspace skills and `AGENTS.md`, `SOUL.md`, `MEMORY.md` under `.openclaw/workspace` |
| Shared | `.mcp.json`, `AGENTS.md`, `.agents/skills` |

Only immediate skill folders with `SKILL.md` are inventoried. Skill scripts are outside this scope. For content review, see [AgentImmune](https://github.com/Sunnylincc/AgentImmune).

The tool reads selected files to hash them and parses strict JSON and TOML configurations. It counts top-level `mcpServers` or `mcp_servers` entries and hook groups without resolving overrides, active status or duplicate servers. Custom locations, nested projects, JSON5 extensions, chat logs and session databases are outside scope. No configuration values, commands, server names, URLs or document contents are printed. The scanner never starts agents or contacts endpoints.

Use stable, trusted local snapshots. Run without elevated privileges, outside the directory being examined. Symlinks encountered under the root are skipped. Avoid untrusted ancestors, concurrent changes and network mounts. Reads can affect access times. For evidence preservation, use a read-only copy. Limits are 1 MiB per file, 16 MiB per tree and 512 entries per skill directory.

## Development

Run `python -m unittest discover -v`. Use only synthetic fixtures in contributions and issue reports. The bundled HTML example uses fictional modification times for reproducibility.
