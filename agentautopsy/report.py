"""Offline reports with no scripts, external assets or raw configuration values."""
from html import escape

NOTE = ("Times are filesystem modification times in UTC. They cannot identify the author "
        "or prove that a tool ran. Counts cover selected paths and parsed settings only.")
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f3f6f5;color:#152c30;
font:16px/1.55 system-ui,sans-serif}main{max-width:1050px;margin:auto;padding:5vw}
header{background:#103c40;color:white;border-radius:18px;padding:28px 32px}
header small{color:#9ee9c3;letter-spacing:2px}h1{font-size:clamp(26px,5vw,44px);margin:8px 0}
h2{font-size:20px;margin:30px 0 10px}p{margin:8px 0}section{display:grid;gap:12px;
grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin:18px 0}
article,li{background:white;border:1px solid #d9e3df;padding:16px;border-radius:12px}
b{display:block;font-size:30px;color:#126553}ul{padding:0;list-style:none}
li{margin:6px 0;overflow-wrap:anywhere}li:first-line{font-weight:600}
small{color:#48646a}aside{background:#fff0da;padding:16px;border-radius:12px}
"""
LABELS = {"files": "Artifacts", "skills": "Skill manifests", "servers": "MCP entries",
          "hook_groups": "Hook groups", "local_commands": "Command entries",
          "remote_urls": "URL entries"}


def clean(value):
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in value).replace("##[", "# #[")


def sections(data):
    if "changes" in data:
        changes = [(k.upper(), clean(path)) for k, paths in data["changes"].items() for path in paths]
        yield "Snapshot comparison", changes or [("No visible text or byte changes", "Check gaps below.")]
    for key, heading in [("gaps", "Coverage gaps"), ("previous_gaps", "Previous coverage gaps")]:
        if data.get(key):
            yield heading, [(clean(k), v) for k, v in data[key].items()]
    prompts, timeline = [], []
    for record in data["timeline"]:
        name = clean(record["path"])
        config = record.get("config", {})
        if config.get("plain_http"):
            prompts.append((name, "HTTP URL present. Verify whether the endpoint is local and trusted."))
        if config.get("inline_headers"):
            prompts.append((name, "Header settings present. Check how sensitive values are supplied."))
        if config.get("hook_groups"):
            prompts.append((name, "Review hook triggers and their commands before trusting this profile."))
        detail = [record["modified_utc"][:19].replace("T", " ") + " UTC",
                  record["profile"], record["kind"], f"{record['bytes']} bytes"]
        detail.extend(f"{v} {k.replace('_', ' ')}" for k, v in config.items() if v)
        timeline.append((name, "  /  ".join(detail)))
    if prompts:
        yield "Review prompts", prompts
    yield "Modification timeline", timeline or [("No matching artifacts", "Check root and scope.")]


def render(data, fmt):
    stats = [(label, data["totals"][k]) for k, label in LABELS.items()]
    partial = data["gaps"] or data.get("previous_gaps")
    status = "INCOMPLETE" if partial else "SELECTED PATHS"
    if fmt == "text":
        lines = [f"AgentAutopsy {data['version']}  |  {status}",
                 "  ·  ".join(f"{label}: {n}" for label, n in stats)]
        for title, rows in sections(data):
            lines.append("\n" + title.upper())
            lines.extend(f"  {name}  —  {info}" for name, info in rows)
        return "\n".join(lines + ["", NOTE])
    parts = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">""",
        f"<title>AgentAutopsy | Local audit</title><style>{STYLE}</style><main>",
        f"<header><small>AGENTAUTOPSY &nbsp; / &nbsp; {status}</small>",
        f"<h1>Local agent artifacts</h1><p>{NOTE}</p></header><section>",
    ]
    parts.extend(f"<article><b>{n}</b>{label}</article>" for label, n in stats)
    parts.append("</section>")
    if partial:
        parts.append("<aside>Incomplete coverage. Check skipped paths before interpreting changes.</aside>")
    for title, rows in sections(data):
        parts.append(f"<h2>{title}</h2><ul>")
        parts.extend(f"<li>{escape(name)}<br><small>{escape(info)}</small></li>" for name, info in rows)
        parts.append("</ul>")
    return "".join(parts) + "</main></html>"
