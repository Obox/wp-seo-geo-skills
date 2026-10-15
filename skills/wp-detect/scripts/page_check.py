#!/usr/bin/env python3
"""On-page SEO checks for one URL, with the WordPress layer when WP-CLI is available. Read-only.

  python3 page_check.py https://example.com/post/
  python3 page_check.py https://example.com/post/ --keyword "widget cleaning"
  python3 page_check.py https://example.com/post/ --wp "wp --path=/srv/site"   # + stored meta, builder, product

Prints JSON: page facts, checks (pass | warn | fail | info, each with evidence and the owner that fixes it),
and, with --wp, the object, stored SEO meta, builder structure, and product data.
"""
import argparse
import json
import re
import sys
import urllib.parse

import wsg
from fetch import analyze, fetch

SINGLETON_TYPES = {"Organization", "WebSite", "Product", "BreadcrumbList", "Article", "BlogPosting", "NewsArticle", "FAQPage", "LocalBusiness"}


def check(out, cid, status, detail, owner=None, evidence=None):
    c = {"id": cid, "status": status, "detail": detail}
    if owner:
        c["owner"] = owner
    if evidence is not None:
        c["evidence"] = evidence
    out.append(c)


def first_words(blocks, n=100):
    words = []
    for b in blocks:
        if b["type"] in ("p", "li", "td", "dd", "blockquote"):
            words += b["text"].split()
        if len(words) >= n:
            break
    return " ".join(words[:n])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--keyword")
    ap.add_argument("--wp")
    ap.add_argument("--ua", default="default")
    args = ap.parse_args()

    r = fetch(args.url, ua=args.ua)
    if r["error"]:
        print(json.dumps({"url": args.url, "error": r["error"]}))
        sys.exit(2)
    a = analyze(r["body"], r["url"]) if "html" in r["headers"].get("content-type", "") else None
    checks = []
    res = {"url": args.url, "final_url": r["url"], "status": r["status"], "redirects": r["redirects"]}

    if r["status"] != 200:
        check(checks, "status", "fail", f"HTTP {r['status']}", "server")
    elif r["redirects"]:
        check(checks, "status", "warn", f"{len(r['redirects'])} redirect(s) before 200: link to the final URL", "content", [c["to"] for c in r["redirects"]])
    else:
        check(checks, "status", "pass", "HTTP 200")
    if not a:
        res["checks"] = checks
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    xr = (r["headers"].get("x-robots-tag") or "").lower()
    robots = ",".join(a["robots"]).lower()
    noindex = "noindex" in robots or "noindex" in xr
    canon = a["canonical"]
    final_n = wsg.norm(r["url"])
    res.update({"title": a["title"], "description": a["description"], "canonical": canon, "robots": a["robots"], "x_robots": xr or None,
                "h1": a["h1"], "word_count": a["word_count"], "jsonld": [(b["emitter"], b["types"]) for b in a["jsonld"]], "microdata": a["microdata"]})

    # Indexability
    if noindex:
        check(checks, "indexable", "fail", "Page is noindex (" + ("X-Robots-Tag" if "noindex" in xr else "meta robots") + "). Intended only for utility or thin pages", "seo-suite", a["robots"] or xr)
    else:
        check(checks, "indexable", "pass", "indexable")
    if not canon:
        check(checks, "canonical", "warn", "No canonical link. Core prints one only on singular pages; the SEO suite normally adds it everywhere", "seo-suite")
    elif len(set(canon)) > 1:
        check(checks, "canonical", "fail", "More than one canonical: two systems print it", "seo-suite", canon)
    elif not canon[0].startswith("http"):
        check(checks, "canonical", "warn", "Relative canonical", "seo-suite", canon[0])
    elif wsg.norm(canon[0]) != final_n:
        check(checks, "canonical", "warn", "Canonical points to another URL; this page will not rank itself", "seo-suite", canon[0])
    else:
        check(checks, "canonical", "pass", "self-referencing canonical")

    # Title
    t = a["title"] or ""
    if not t:
        check(checks, "title", "fail", "No <title>", "seo-suite")
    else:
        px = wsg.pixel_width(t, 20)
        status = "pass" if 30 <= len(t) <= 60 and px <= 580 else "warn"
        check(checks, "title", status, f"{len(t)} chars, ~{px}px (aim 30-60 chars, under ~580px)", "seo-suite", t)
    if a["title_count"] > 1:
        check(checks, "title-count", "fail", f"{a['title_count']} <title> tags: theme or plugin prints a second one", "theme", a["title_count"])

    # Description
    d = a["description"]
    if not d:
        check(checks, "description", "warn", "No meta description: search engines will pick text from the page", "seo-suite")
    elif len(d) > 1:
        check(checks, "description", "fail", f"{len(d)} meta descriptions: two systems print it (see theme adapter, e.g. Hello Elementor)", "theme", d)
    else:
        ln = len(d[0])
        check(checks, "description", "pass" if 70 <= ln <= 160 else "warn", f"{ln} chars (aim 70-160)", "seo-suite", d[0])

    # Headings
    h1 = a["h1"]
    if len(h1) == 0:
        check(checks, "h1", "fail", "No H1", "theme")
    elif len(h1) > 1:
        check(checks, "h1", "warn", f"{len(h1)} H1s. Usually the theme prints the title as H1 and the content adds another", "content", h1)
    else:
        check(checks, "h1", "pass", "one H1", evidence=h1[0])
    skips = []
    prev = None
    for h in a["headings"]:
        if prev and h["level"] > prev + 1:
            skips.append(f"H{prev} -> H{h['level']} '{h['text'][:60]}'")
        prev = h["level"]
    check(checks, "heading-order", "warn" if skips else "pass", "Heading levels skip: " + "; ".join(skips) if skips else "no skipped levels", "content" if skips else None)

    # Content
    wc = a["word_count"]
    check(checks, "word-count", "info", f"{wc} words of readable text (nav, header, footer, forms excluded)")
    missing_alt = [i["src"] for i in a["images"] if i["alt"] is None]
    empty_alt = [i["src"] for i in a["images"] if i["alt"] == ""]
    check(checks, "image-alt", "warn" if missing_alt else "pass", f"{len(missing_alt)} of {len(a['images'])} images have no alt attribute; {len(empty_alt)} have alt=\"\" (decorative)",
          "content" if missing_alt else None, missing_alt[:10] or None)
    content_links = [l for l in a["links"]["internal"] if not l["chrome"] and wsg.norm(l["href"].split("#")[0]) != final_n]
    check(checks, "internal-links", "pass" if len(content_links) >= 2 else "warn", f"{len(content_links)} internal links in the content area, {len(a['links']['external'])} external", "content" if len(content_links) < 2 else None)
    generic = [l["text"] for l in content_links if l["text"].strip().lower() in ("click here", "here", "read more", "more", "this", "link")]
    if generic:
        check(checks, "anchor-text", "warn", "Generic anchor text", "content", generic)

    # Schema
    by_type = {}
    for b in a["jsonld"]:
        if not b["valid_json"]:
            check(checks, "jsonld-valid", "fail", "A JSON-LD block is not valid JSON", b["emitter"])
        for ty in b["types"]:
            by_type.setdefault(ty, set()).add(b["emitter"])
    dups = {ty: sorted(e) for ty, e in by_type.items() if ty in SINGLETON_TYPES and len(e) > 1}
    if dups:
        check(checks, "schema-duplicates", "fail", "The same entity type is emitted by more than one system", "seo-suite", dups)
    if a["microdata"] and a["jsonld"]:
        check(checks, "schema-microdata", "warn", "Theme microdata next to JSON-LD (see theme adapter for the off switch)", "theme", a["microdata"])
    check(checks, "schema-types", "info", "JSON-LD types by emitter", evidence={e: sorted({t for b in a["jsonld"] if b["emitter"] == e for t in b["types"]}) for e in {b["emitter"] for b in a["jsonld"]}})

    # Social and language
    og = a["og"]
    miss = [k for k in ("og:title", "og:description", "og:image") if not og.get(k)]
    check(checks, "open-graph", "warn" if miss else "pass", "Missing " + ", ".join(miss) if miss else "og:title, og:description, og:image present", "seo-suite" if miss else None)
    check(checks, "lang", "pass" if a["lang"] else "warn", f"html lang={a['lang']}" if a["lang"] else "No lang attribute on <html>", None if a["lang"] else "theme")
    if r["url"].startswith("https://"):
        mixed = sorted({i["src"] for i in a["images"] if i["src"].startswith("http://")})
        if mixed:
            check(checks, "mixed-content", "warn", "Images loaded over http on an https page", "content", mixed[:10])

    # Keyword placement
    if args.keyword:
        kw = args.keyword.lower()
        kt = set(wsg.tokens(kw))
        def has(text):
            text = (text or "").lower()
            return kw in text or (kt and kt <= set(wsg.tokens(text)))
        slug = urllib.parse.unquote(urllib.parse.urlparse(r["url"]).path).replace("-", " ")
        intro = first_words(a["text_blocks"])
        places = {"title": has(t), "h1": any(has(x) for x in h1), "description": any(has(x) for x in d), "first_100_words": has(intro),
                  "slug": has(slug), "subheading": any(has(h["text"]) for h in a["headings"] if h["level"] in (2, 3))}
        body = " ".join(b["text"] for b in a["text_blocks"]).lower()
        count = body.count(kw)
        check(checks, "keyword", "pass" if places["title"] and places["h1"] and places["first_100_words"] else "warn",
              f"'{args.keyword}' placement; {count} exact occurrence(s) in {wc} words", "content", places)

    # WordPress layer
    if args.wp:
        wp = {}
        try:
            obj = wsg.run_php(args.wp, "wp_object.php", "resolve", r["url"])["objects"].get(r["url"], {})
        except RuntimeError as e:
            obj = {"error": str(e)}
        wp["object"] = obj
        if obj.get("kind") in ("post", "term"):
            st = wsg.stored_meta(args.wp, [obj])
            if "error" in st:
                wp["stored_error"] = st["error"]
            else:
                s = st.get((obj["kind"], obj["id"]), {})
                wp["stored"] = s
                if s.get("title") and t and s["title"].strip() not in t:
                    check(checks, "stored-vs-rendered-title", "warn", "A stored SEO title exists but the rendered title differs (cache, template variables, or another system)", "seo-suite", {"stored": s["title"], "rendered": t})
                if not s.get("title"):
                    check(checks, "title-source", "info", "No per-page SEO title stored: the suite's title template produces the rendered title")
                if s.get("description") and d and s["description"].strip()[:50] not in d[0]:
                    check(checks, "stored-vs-rendered-description", "warn", "Stored description differs from the rendered one", "seo-suite", {"stored": s["description"], "rendered": d})
                if s.get("noindex") is True and not noindex:
                    check(checks, "stored-vs-rendered-robots", "warn", "noindex is stored but the page renders indexable (cache?)", "seo-suite")
        if obj.get("kind") == "post":
            try:
                ext = wsg.run_php(args.wp, "builder_content.php", "extract", obj["id"])
                wp["builder"] = {k: ext.get(k) for k in ("format", "writable", "why_not", "word_count", "headings", "faq", "dynamic")}
                src_h1 = [h for h in (ext.get("headings") or []) if str(h.get("level", "")).lower() in ("1", "h1")]
                if len(h1) > 1 and src_h1:
                    check(checks, "h1-owner", "info", f"{len(src_h1)} H1 heading(s) come from the post content ({ext.get('format')}); the theme prints the title as another H1. Change the content heading to H2 (builder_content.php set_heading_level)", "content", [h.get("text") for h in src_h1])
            except RuntimeError as e:
                wp["builder_error"] = str(e)[:300]
            if obj.get("type") == "product":
                try:
                    pr = wsg.run_php(args.wp, "woo_catalog.php", "product", obj["id"])
                    wp["product"] = {k: pr.get(k) for k in ("short_words", "long_words", "description_owner", "images_detail", "images_missing_alt", "visibility", "stock_status", "variations")}
                    if pr.get("images_missing_alt"):
                        check(checks, "product-image-alt", "warn", "Product featured or gallery images without alt text", "content", pr["images_missing_alt"])
                    if not pr.get("short_words"):
                        check(checks, "product-short-description", "warn", "No short description", "content")
                    if (pr.get("long_words") or 0) < 150:
                        check(checks, "product-long-description", "warn", f"Long description is {pr.get('long_words')} words; thin for a product page", "content")
                    owners = sorted(e for ty, e in ((ty, e) for ty, es in by_type.items() for e in es) if ty in ("Product", "ProductGroup"))
                    check(checks, "product-schema-owner", "info" if len(owners) == 1 else "fail", "Product JSON-LD emitted by: " + (", ".join(owners) or "nobody"), "seo-suite" if len(owners) != 1 else None, owners)
                except RuntimeError as e:
                    wp["product_error"] = str(e)[:300]
        res["wp"] = wp

    order = {"fail": 0, "warn": 1, "info": 2, "pass": 3}
    res["summary"] = {k: sum(1 for c in checks if c["status"] == k) for k in order}
    res["checks"] = sorted(checks, key=lambda c: order[c["status"]])
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
