#!/usr/bin/env python3
"""Sitemap and robots.txt check for a WordPress site. Read-only.

  python3 sitemap_check.py https://example.com
  python3 sitemap_check.py https://example.com --sample 10              # URLs validated per child sitemap
  python3 sitemap_check.py https://example.com --wp "wp --path=..."     # + physical files, public types, shop indexation

Reports: who serves robots.txt and the sitemap, rules that block crawling, the sitemap index and children, a second
generator competing with the suite (core wp-sitemap.xml still on), public post types or taxonomies missing from the
sitemap, and sampled sitemap URLs that error, redirect, are noindex, or canonicalize elsewhere.
"""
import argparse
import json
import re
from collections import Counter

import wsg
from fetch import analyze, fetch
from site_audit import AI_BOTS, blocked_root, robots_groups


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--sample", type=int, default=5)
    ap.add_argument("--wp")
    args = ap.parse_args()
    base = wsg.base_of(args.url)
    F, not_checked = [], []
    out = {"base": base}

    settings = {}
    if args.wp:
        try:
            settings = wsg.run_php(args.wp, "wp_object.php", "settings")
        except RuntimeError as e:
            not_checked.append(f"WordPress settings: {str(e)[:200]}")

    # robots.txt
    r = fetch(base + "/robots.txt")
    body = r["body"] if r["status"] == 200 else ""
    groups = robots_groups(body)
    sm_lines = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", body)
    origin = "physical file" if settings.get("physical_robots_txt") else ("virtual (WordPress)" if settings else "unknown (needs WP-CLI)")
    out["robots_txt"] = {"status": r["status"], "origin": origin, "sitemap_lines": sm_lines, "groups": {k: v for k, v in groups.items()},
                         "ai_crawlers": {b: ("blocked" if blocked_root(groups.get(b.lower(), [])) else "allowed" if b.lower() in groups else "default (*)") for b in AI_BOTS}}
    if r["status"] != 200:
        F.append(wsg.finding("medium", "robots.txt not served", base + "/robots.txt", f"HTTP {r['status']}", "server", code="robots-missing"))
    if blocked_root(groups.get("*", [])):
        F.append(wsg.finding("critical", "robots.txt blocks every crawler from the whole site", base + "/robots.txt", "User-agent: * / Disallow: /", "seo-suite", code="robots-block-all"))
    if settings.get("blog_public") == 0:
        F.append(wsg.finding("critical", "Search engines discouraged (blog_public = 0): WordPress adds noindex and a restrictive robots.txt", base, owner="WordPress settings", code="blog-public-off"))
    for v in [v for k, v in groups.get("*", []) if k == "disallow"]:
        if re.match(r"^/wp-(content|includes)/?$", v):
            F.append(wsg.finding("medium", "robots.txt blocks theme/plugin assets", base + "/robots.txt", f"Disallow: {v}", "seo-suite", code="robots-blocks-assets"))
    if body and not sm_lines:
        F.append(wsg.finding("low", "robots.txt has no Sitemap line", base + "/robots.txt", owner="seo-suite", code="robots-no-sitemap"))
    for line in sm_lines:
        if wsg.base_of(line) != base:
            F.append(wsg.finding("medium", "robots.txt Sitemap line points to another host or scheme", line, owner="seo-suite", code="robots-sitemap-host"))
    if settings.get("physical_robots_txt"):
        F.append(wsg.finding("info", "A physical robots.txt file is served; the SEO suite's robots.txt editor has no effect until it is removed (a server change, not done by this pack)", base + "/robots.txt", owner="server", code="robots-physical"))

    # sitemap
    sm = wsg.sitemap_discover(base, body)
    out["sitemap"] = {k: sm[k] for k in ("index", "source", "children", "unlisted")}
    out["sitemap"]["url_count"] = len(sm["urls"])
    if not sm["index"]:
        F.append(wsg.finding("high", "No XML sitemap found", base, "robots.txt Sitemap lines and /sitemap_index.xml, /sitemap.xml, /sitemaps.xml, /wp-sitemap.xml", "seo-suite", code="sitemap-missing"))
    else:
        if sm_lines and not any(wsg.norm(l) in (wsg.norm(sm["index"]), wsg.norm(sm.get("final", ""))) for l in sm_lines):
            F.append(wsg.finding("low", "robots.txt Sitemap line differs from the sitemap index found", sm["index"], sm_lines, "seo-suite", code="robots-sitemap-mismatch"))
        if sm["source"] != "core":
            core = fetch(base + "/wp-sitemap.xml", follow=False)
            if core["status"] == 200 and "<sitemapindex" in core["body"].lower():
                F.append(wsg.finding("medium", "WordPress core sitemap is still served next to the suite's sitemap", base + "/wp-sitemap.xml", f"suite sitemap: {sm['index']}", "seo-suite", "The suite normally turns core sitemaps off; check its sitemap setting or a plugin that re-enables wp_sitemaps_enabled", "sitemap-duplicate-core"))
        for c in sm["children"]:
            if c.get("status") != 200:
                F.append(wsg.finding("high", "Child sitemap listed in the index does not load", c["url"], f"HTTP {c.get('status')}", "seo-suite", code="sitemap-child-error"))
            elif c.get("urls") == 0:
                F.append(wsg.finding("low", "Empty child sitemap", c["url"], owner="seo-suite", code="sitemap-child-empty"))
        for u in sm["unlisted"]:
            F.append(wsg.finding("medium", "Child sitemap serves URLs but is not listed in the index", u, owner="seo-suite", code="sitemap-unlisted-child"))
        if any(not c.get("lastmod") for c in sm["children"] if c.get("status") == 200):
            F.append(wsg.finding("low", "Child sitemaps without lastmod", [c["url"] for c in sm["children"] if c.get("status") == 200 and not c.get("lastmod")], owner="seo-suite", code="sitemap-lastmod"))
        if settings.get("public_post_types"):
            names = " ".join(c["url"] for c in sm["children"]).lower()
            counts = settings.get("published_counts") or {}
            for t in settings["public_post_types"]:
                if counts and not counts.get(t):
                    continue
                key = {"post": "post", "page": "page"}.get(t, t)
                if key not in names and not re.search(rf"posttype-{key}|{key}s?[-_]sitemap|sitemap[-_]{key}", names):
                    F.append(wsg.finding("medium", f"Public post type '{t}' has no child sitemap", sm["index"], owner="seo-suite", fix="Enable it in the suite's sitemap settings if its URLs should be indexed", code="sitemap-type-missing"))
            for t in [t for t in settings.get("public_taxonomies", []) if t in ("category", "product_cat")]:
                if t not in names and not re.search(rf"taxonomies-{t}|{t}[-_]sitemap", names):
                    F.append(wsg.finding("low" if t == "category" else "medium", f"Taxonomy '{t}' has no child sitemap", sm["index"], owner="seo-suite", code="sitemap-tax-missing"))

        # sample URLs per child
        checked = []
        by_child = {}
        for c in sm["children"]:
            if c.get("status") != 200:
                continue
            cr = fetch(c["url"])
            locs = [u.replace("&amp;", "&") for u in wsg.LOC.findall(cr["body"])][: args.sample]
            by_child[c["url"]] = locs
        for child, locs in by_child.items():
            for u in locs:
                pr = fetch(u)
                a = analyze(pr["body"], pr["url"]) if pr["status"] == 200 and "html" in pr["headers"].get("content-type", "") else None
                rec = {"url": u, "child": child, "status": pr["status"], "final": pr["url"]}
                if pr["redirects"]:
                    F.append(wsg.finding("medium", "Sitemap URL redirects", u, f"-> {pr['url']}", "seo-suite", code="sitemap-url-redirect"))
                elif pr["status"] != 200:
                    F.append(wsg.finding("high", "Sitemap URL returns an error", u, f"HTTP {pr['status']}", "seo-suite", code="sitemap-url-error"))
                elif a:
                    rob = (",".join(a["robots"]) + "," + (pr["headers"].get("x-robots-tag") or "")).lower()
                    canon = (a["canonical"] or [None])[0]
                    rec.update({"noindex": "noindex" in rob, "canonical": canon})
                    if "noindex" in rob:
                        F.append(wsg.finding("medium", "Noindexed URL listed in the sitemap", u, a["robots"], "seo-suite", code="sitemap-noindex"))
                    elif canon and wsg.norm(canon) != wsg.norm(pr["url"]):
                        F.append(wsg.finding("medium", "Sitemap URL canonicalizes elsewhere", u, canon, "seo-suite", code="sitemap-noncanonical"))
                checked.append(rec)
        out["sampled"] = len(checked)

    # shop
    if args.wp and "product" in (settings.get("public_post_types") or []):
        try:
            idx = wsg.run_php(args.wp, "woo_catalog.php", "indexation")
            out["shop"] = {k: idx.get(k) for k in ("coming_soon", "sitemap")}
            seen = {wsg.norm(f["url"]) for f in F if isinstance(f.get("url"), str) and f.get("code", "").startswith("sitemap-")}
            for f in idx.get("findings", []):
                if wsg.norm(f["url"]) in seen and "in the sitemap" in f["finding"]:
                    continue
                F.append(wsg.finding(f["severity"], "Shop: " + f["finding"], f["url"], owner="seo-suite", fix="See wp-ecommerce-seo", code="shop-indexation"))
        except RuntimeError as e:
            not_checked.append(f"shop indexation: {str(e)[:200]}")
    elif not args.wp:
        not_checked.append("physical vs virtual robots.txt, public post types, and shop indexation (need --wp)")

    F = wsg.sort_findings(F)
    out.update({"summary": dict(Counter(f["severity"] for f in F)), "findings": F, "not_checked": not_checked})
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
