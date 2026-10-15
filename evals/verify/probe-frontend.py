#!/usr/bin/env python3
"""Fetch URLs from a test site and print the SEO-relevant output as JSON.

Usage: probe-frontend.py BASE_URL PATH [PATH ...]
Reports status, <title>, meta description, canonical, meta robots, X-Robots-Tag,
JSON-LD @type values and the generator of each JSON-LD block. Read-only.
"""
import json
import re
import sys
import urllib.error
import urllib.request


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "wp-seo-geo-skills-verify/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def attr(tag, name):
    m = re.search(r'\b%s\s*=\s*("([^"]*)"|\'([^\']*)\')' % name, tag, re.I)
    return (m.group(2) if m.group(2) is not None else m.group(3)) if m else None


def types_of(node, acc):
    if isinstance(node, dict):
        t = node.get("@type")
        if t:
            acc.extend(t if isinstance(t, list) else [t])
        for v in node.values():
            types_of(v, acc)
    elif isinstance(node, list):
        for v in node:
            types_of(v, acc)
    return acc


def inspect(html, headers):
    head = html.split("</head>", 1)[0]
    out = {}
    m = re.search(r"<title[^>]*>(.*?)</title>", head, re.S | re.I)
    out["titles"] = len(re.findall(r"<title[\s>]", head, re.I))
    out["title"] = m.group(1).strip() if m else None
    metas = re.findall(r"<meta\b[^>]*>", head, re.I)
    links = re.findall(r"<link\b[^>]*>", head, re.I)
    out["description"] = [attr(t, "content") for t in metas if (attr(t, "name") or "").lower() == "description"]
    out["robots"] = [attr(t, "content") for t in metas if (attr(t, "name") or "").lower() == "robots"]
    out["canonical"] = [attr(t, "href") for t in links if (attr(t, "rel") or "").lower() == "canonical"]
    out["og_title"] = [attr(t, "content") for t in metas if (attr(t, "property") or "").lower() == "og:title"]
    out["x_robots_tag"] = headers.get("X-Robots-Tag")
    blocks = re.findall(r"<script\b([^>]*)type=[\"']application/ld\+json[\"']([^>]*)>(.*?)</script>", html, re.S | re.I)
    out["jsonld"] = []
    for pre, post, body in blocks:
        tag = pre + post
        try:
            data = json.loads(body)
            t = sorted(set(types_of(data, [])))
        except ValueError:
            t = ["<invalid JSON>"]
        out["jsonld"].append({"class": attr(tag, "class"), "id": attr(tag, "id"), "types": t})
    comments = re.findall(r"<!--\s*(.{0,80}?(?:SEO|Yoast|Rank Math|All in One|SEOPress|Slim|SureRank|SiteSEO|Framework).{0,40}?)-->", head, re.I)
    out["generator_comments"] = [c.strip() for c in comments][:6]
    return out


def main():
    base = sys.argv[1].rstrip("/")
    result = {}
    for path in sys.argv[2:]:
        status, headers, body = fetch(base + path)
        ctype = headers.get("Content-Type", "")
        entry = {"status": status, "content_type": ctype.split(";")[0]}
        if "html" in ctype:
            entry.update(inspect(body, headers))
        elif "xml" in ctype or path.endswith(".xml"):
            entry["locs"] = re.findall(r"<loc>(.*?)</loc>", body)[:12]
        elif "text/plain" in ctype:
            entry["body"] = body.strip().splitlines()
        result[path] = entry
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
