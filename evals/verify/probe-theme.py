#!/usr/bin/env python3
"""Report theme-generated SEO output on a page: JSON-LD blocks, schema.org
microdata, breadcrumb markup and H1 count. Usage: probe-theme.py URL [URL...]"""
import json
import re
import sys
import urllib.request


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "verify"}), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


out = {}
for url in sys.argv[1:]:
    h = get(url)
    body = h.split("<body", 1)[1] if "<body" in h else h
    itemtypes = re.findall(r'itemtype=["\']https?://schema\.org/([A-Za-z]+)', h)
    ld = re.findall(r"<script\b([^>]*application/ld\+json[^>]*)>(.*?)</script>", h, re.S | re.I)
    ld_types = []
    for attrs, raw in ld:
        m = re.search(r"class=[\"']([^\"']+)", attrs)
        t = re.findall(r'"@type"\s*:\s*"([A-Za-z]+)"', raw)
        ld_types.append({"class": m.group(1) if m else None, "types": sorted(set(t))})
    out[url] = {
        "h1": [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<h1\b[^>]*>(.*?)</h1>", body, re.S)],
        "microdata_itemtypes": sorted(set(itemtypes)),
        "microdata_count": len(itemtypes),
        "jsonld": ld_types,
        "breadcrumb_markup": bool(re.search(r'class=["\'][^"\']*(breadcrumb|ast-breadcrumbs|rank-math-breadcrumb|yoast-breadcrumbs)', body, re.I)),
    }
print(json.dumps(out, indent=2))
