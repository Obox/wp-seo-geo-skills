#!/usr/bin/env python3
"""stdio MCP server for the WordPress SEO + GEO full audit.

One tool, wp_seo_geo_audit. It runs scripts/full_audit.py and returns the summary plus the
paths of the markdown report and the JSON queue. The audit is read-only.

  python3 scripts/mcp_server.py

Cursor and Claude Desktop both speak this transport (Content-Length framed JSON-RPC).
A WP-CLI prefix can be passed as the tool argument `wp` or as the environment variable WP_CLI.
Application passwords stay in WP_USER and WP_APP_PASSWORD. Never put them in the tool arguments.
"""
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import full_audit

PROTOCOL = "2024-11-05"
SERVER = {"name": "wp-seo-geo", "version": "1.0.0"}
TOOL = {
    "name": "wp_seo_geo_audit",
    "description": (
        "Run a full WordPress SEO and GEO audit and return a report plus a queue Claude or Cursor can continue. "
        "Modes: blitz (apply only reversible mechanical fixes after one backup confirmation), guided (draft fixes and "
        "approve one batch at a time), review (the default; list mechanical fixes, wait on copy and policy), "
        "strict (evidence and a question per item; a person decides before any draft). "
        "Read-only. The call can take several minutes. Pass a lower limit if the client times out."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "Site home URL, for example https://example.com"},
            "mode": {
                "type": "string",
                "enum": ["blitz", "guided", "review", "strict"],
                "description": "blitz (wild), guided, review (default), or strict. Aliases wild and manual are accepted.",
            },
            "wp": {"type": "string", "description": "WP-CLI prefix, for example wp --path=/srv/site. Omit to use the WP_CLI environment variable."},
            "limit": {"type": "integer", "description": "Maximum URLs to crawl. Overrides the mode default."},
            "keywords": {"type": "string", "description": "Path to a keyword file."},
            "gsc": {"type": "string", "description": "Path to a Search Console export."},
            "measurement": {"type": "string", "description": "Path to a geo_panel.py JSON file with observed answer-engine results."},
        },
        "required": ["url"],
    },
}


def read_message():
    line = sys.stdin.buffer.readline()
    if not line:
        return None
    if line.lower().startswith(b"content-length:"):
        length = int(line.split(b":", 1)[1].strip())
        while True:
            header = sys.stdin.buffer.readline()
            if header in (b"\r\n", b"\n", b""):
                break
        return json.loads(sys.stdin.buffer.read(length))
    return json.loads(line.decode())


def write_message(obj):
    data = json.dumps(obj).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


def reply(mid, result=None, error=None):
    if error is not None:
        write_message({"jsonrpc": "2.0", "id": mid, "error": error})
    else:
        write_message({"jsonrpc": "2.0", "id": mid, "result": result})


def summarize(report):
    s = report["summary"]
    geo = report.get("geo") or {}
    score = "not measured" if geo.get("score") is None else f"{geo['score']} ({geo.get('grade')})"
    lines = [
        report["stack_line"],
        f"Mode: {report['mode']}. {report['agent']['instructions']}",
        f"Items: {s['items']}. Gates: {s['gates']}. Severity: {s['severity']}.",
        f"GEO score: {score}.",
        f"Report: {report['markdown_path']}",
        f"Queue: {report['json_path']}",
        "",
        "First items:",
    ]
    for item in report["queue"][:20]:
        lines.append(f"- {item['id']} [{item['gate']}] {item['severity']} {item['title']}")
    if len(report["queue"]) > 20:
        lines.append(f"- … {len(report['queue']) - 20} more in the JSON queue")
    if report["not_checked"]:
        lines.append("")
        lines.append("Not checked: " + "; ".join(report["not_checked"][:8]))
    return "\n".join(lines)


def call_audit(arguments):
    args = arguments or {}
    url = args.get("url")
    if not url or not isinstance(url, str):
        raise RuntimeError("url is required")
    wp = args.get("wp") or os.environ.get("WP_CLI") or None
    report = full_audit.audit(
        url,
        mode=args.get("mode") or "review",
        wp=wp,
        limit=args.get("limit"),
        keywords=args.get("keywords"),
        gsc=args.get("gsc"),
        measurement=args.get("measurement"),
        out=os.environ.get("WP_SEO_GEO_DIR", ".wp-seo-geo"),
    )
    return summarize(report)


def handle(msg):
    method = msg.get("method", "")
    mid = msg.get("id")
    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        version = ((msg.get("params") or {}).get("protocolVersion")) or PROTOCOL
        return reply(mid, {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER,
        })
    if method == "ping":
        return reply(mid, {})
    if method == "tools/list":
        return reply(mid, {"tools": [TOOL]})
    if method == "tools/call":
        params = msg.get("params") or {}
        if params.get("name") != TOOL["name"]:
            return reply(mid, error={"code": -32602, "message": f"unknown tool {params.get('name')}"})
        try:
            text = call_audit(params.get("arguments") or {})
            return reply(mid, {"content": [{"type": "text", "text": text}], "isError": False})
        except (Exception, SystemExit) as e:
            err = e.code if isinstance(e, SystemExit) and isinstance(e.code, str) else str(e)
            traceback.print_exc(file=sys.stderr)
            return reply(mid, {"content": [{"type": "text", "text": err}], "isError": True})
    if mid is None:
        return None
    return reply(mid, error={"code": -32601, "message": f"method not found: {method}"})


def main():
    while True:
        msg = read_message()
        if msg is None:
            return
        handle(msg)


if __name__ == "__main__":
    main()
