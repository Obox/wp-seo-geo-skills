#!/usr/bin/env python3
"""Probe a WooCommerce test site: Product schema owners, utility-page robots,
and product sitemap membership. Usage: probe-shop.py BASE_URL > result.json"""
import json
import re
import subprocess
import sys
import urllib.request

BASE = sys.argv[1].rstrip("/")
HERE = __file__.rsplit("/", 1)[0]
PAGES = ["/product/probe-simple/", "/product/probe-oos/", "/product/probe-hidden/",
         "/product/probe-variable/", "/product/probe-variable/?attribute_size=S",
         "/product-category/probe-widgets/", "/shop/", "/cart/", "/checkout/",
         "/my-account/", "/?s=probe&post_type=product"]
INDEXES = ["/sitemap_index.xml", "/sitemap.xml", "/sitemaps.xml", "/wp-sitemap.xml"]


def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "verify"}), timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


def product_blocks(html):
    """Return (block-class, types) for every JSON-LD block that has Product or Offer."""
    res = []
    for attrs, body in re.findall(r"<script\b([^>]*application/ld\+json[^>]*)>(.*?)</script>", html, re.S | re.I):
        try:
            data = json.loads(body)
        except ValueError:
            continue
        types = set()

        def walk(n):
            if isinstance(n, dict):
                t = n.get("@type")
                types.update(t if isinstance(t, list) else [t] if t else [])
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        walk(data)
        m = re.search(r"class=[\"']([^\"']+)", attrs)
        res.append({"class": m.group(1) if m else None, "types": sorted(t for t in types if isinstance(t, str))})
    return res


front = json.loads(subprocess.check_output([sys.executable, HERE + "/probe-frontend.py", BASE] + PAGES))
out = {"pages": {}, "sitemap": {}}
for p in PAGES:
    v = front[p]
    status, html = get(BASE + p)
    out["pages"][p] = {
        "status": v["status"], "title": v.get("title"), "robots": v.get("robots"),
        "canonical": v.get("canonical"),
        "jsonld": product_blocks(html) if v["status"] == 200 else [],
    }

seen = set()
for idx in INDEXES:
    status, xml = get(BASE + idx)
    if status != 200 or not xml:
        continue
    locs = re.findall(r"<loc>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</loc>", xml)
    children = [l for l in locs if l.endswith(".xml")]
    urls = [l for l in locs if not l.endswith(".xml")]
    for child in children:
        if child in seen:
            continue
        seen.add(child)
        s2, x2 = get(child)
        urls += re.findall(r"<loc>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</loc>", x2)
    out["sitemap"][idx] = {"children": children,
                           "product_urls": sorted(u.replace(BASE, "") for u in urls if "/product" in u or "/shop" in u)}
print(json.dumps(out, indent=2))
