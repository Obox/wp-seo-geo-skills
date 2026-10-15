#!/usr/bin/env python3
"""URL-only (or REST) fingerprint. Standard library only, read-only.

  python3 detect_url.py https://example.com
  WP_USER=editor WP_APP_PASSWORD=xxxx python3 detect_url.py https://example.com   # adds REST plugin/theme lists

Everything here is inferred from public output unless the REST plugin and theme
endpoints answer. Inferred fields are listed in "unknown" when they cannot be
confirmed. Signatures come from references/verification-matrix.md section 1.
"""
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import analyze, fetch  # noqa: E402

SUITE_NAMES = {
    "yoast": "Yoast SEO", "rankmath": "Rank Math", "aioseo": "All in One SEO", "siteseo": "SiteSEO",
    "surerank": "SureRank", "seopress": "SEOPress", "seo-framework": "The SEO Framework", "slim-seo": "Slim SEO",
}
SUITE_SLUGS = {
    "wordpress-seo": "yoast", "seo-by-rank-math": "rankmath", "all-in-one-seo-pack": "aioseo", "all-in-one-seo-pack-pro": "aioseo",
    "siteseo": "siteseo", "surerank": "surerank", "wp-seopress": "seopress", "autodescription": "seo-framework", "slim-seo": "slim-seo",
}
PRO_SLUGS = {
    "wordpress-seo-premium", "wpseo-woocommerce", "wpseo-local", "wpseo-news", "wpseo-video", "seo-by-rank-math-pro",
    "all-in-one-seo-pack-pro", "siteseo-pro", "surerank-pro", "wp-seopress-pro", "the-seo-framework-extension-manager", "slim-seo-pro",
}
GENERIC_SUITES = {"squirrly-seo", "smartcrawl-seo", "wpmu-dev-seo", "seo-simple-pack", "wp-meta-seo", "premium-seo-pack", "seo-ultimate", "platinum-seo-pack", "seo-by-10web"}
SITEMAP_URLS = {
    "yoast": "/sitemap_index.xml", "rankmath": "/sitemap_index.xml", "aioseo": "/sitemap.xml", "siteseo": "/sitemaps.xml",
    "surerank": "/sitemap_index.xml", "seopress": "/sitemaps.xml", "seo-framework": "/sitemap.xml", "slim-seo": "/sitemap.xml",
}
THEME_ADAPTERS = {
    "hello-elementor": "hello-elementor", "hello-biz": "hello-elementor", "astra": "astra", "generatepress": "generatepress",
    "kadence": "kadence", "oceanwp": "oceanwp", "blocksy": "blocksy", "neve": "neve", "flatsome": "flatsome",
    "twentytwentyfive": "block-themes", "twentytwentyfour": "block-themes", "twentytwentythree": "block-themes",
    "twentytwentytwo": "block-themes", "divi": "divi", "extra": "divi", "bricks": "bricks",
}
NO_SCHEMA_THEMES = {"hello-elementor", "neve", "block-themes"}


def get_json(url, auth=None):
    r = fetch(url, auth=auth, headers={"Accept": "application/json"})
    if r["status"] != 200:
        return None, r["status"]
    try:
        return json.loads(r["body"]), 200
    except ValueError:
        return None, r["status"]


def suite_evidence(page, namespaces, rest_post):
    ev = {}

    def add(adapter, why):
        ev.setdefault(adapter, []).append(why)

    comments = " ".join(page.get("seo_comments", []))
    if "Yoast SEO plugin" in comments:
        add("yoast", "html comment")
    if "Rank Math" in comments:
        add("rankmath", "html comment")
    if "The SEO Framework" in comments:
        add("seo-framework", "html comment")
    if "SureRank" in comments:
        add("surerank", "html comment")
    for g in page.get("generator", []):
        if "All in One SEO" in g:
            add("aioseo", "generator meta")
    for b in page.get("jsonld", []):
        if b["emitter"] not in ("plain", "woocommerce"):
            add(b["emitter"], "json-ld marker")
    if re.search(r"\bsurerank-\d", page.get("body_class", "")):
        add("surerank", "body class")
    for ns, adapter in (("yoast/v1", "yoast"), ("rankmath/v1", "rankmath"), ("aioseo/v1", "aioseo"), ("surerank/v1", "surerank"), ("seopress/v1", "seopress"), ("slim-seo", "slim-seo")):
        if ns in namespaces:
            add(adapter, f"rest namespace {ns}")
    if rest_post:
        if "yoast_head_json" in rest_post:
            add("yoast", "rest field yoast_head_json")
        if "aioseo_head_json" in rest_post:
            add("aioseo", "rest field aioseo_head_json")
    version = None
    m = re.search(r"Yoast SEO plugin v([\d.]+)", comments) or re.search(r"All in One SEO \(AIOSEO\) ([\d.]+)", " ".join(page.get("generator", [])))
    if m:
        version = m.group(1)
    m2 = re.search(r"\bsurerank-([\d.]+)", page.get("body_class", ""))
    if m2:
        version = m2.group(1)
    return ev, version


def detect(url):
    url = url.rstrip("/") + "/"
    auth = (os.environ["WP_USER"], os.environ["WP_APP_PASSWORD"]) if os.environ.get("WP_USER") and os.environ.get("WP_APP_PASSWORD") else None
    unknown = []
    conflicts = []

    def conflict(code, severity, blocks, detail):
        conflicts.append({"code": code, "severity": severity, "blocks": blocks, "detail": detail + " (inferred from public output)"})

    home_r = fetch(url)
    if home_r["error"]:
        raise SystemExit(f"cannot fetch {url}: {home_r['error']}")
    home = analyze(home_r["body"], home_r["url"])
    base = home_r["url"].rstrip("/")

    index, _ = get_json(base + "/wp-json/")
    namespaces = (index or {}).get("namespaces", [])
    is_wp = bool(index) or "/wp-content/" in home_r["body"] or any("WordPress" in g for g in home["generator"])
    wp_version = next((g.split()[-1] for g in home["generator"] if g.startswith("WordPress")), None)

    # A recent post for page-level signals.
    posts, _ = get_json(base + "/wp-json/wp/v2/posts?per_page=1")
    rest_post = posts[0] if isinstance(posts, list) and posts else None
    post_url = rest_post.get("link") if rest_post else None
    post = analyze(fetch(post_url)["body"], post_url) if post_url else home
    dup_desc = [post_url or url] if len(post["description"]) > 1 else []

    # REST plugin/theme lists (authenticated, needs activate_plugins / switch_themes).
    plugins = themes = None
    source = "url"
    if auth:
        plugins, st = get_json(base + "/wp-json/wp/v2/plugins?status=active", auth)
        themes, _ = get_json(base + "/wp-json/wp/v2/themes?status=active", auth)
        source = "rest"
        if plugins is None:
            unknown.append(f"active plugin list (REST /wp/v2/plugins returned {st}; needs a user who can manage plugins)")

    # SEO suite.
    pro = []
    seo = {"adapter": "none", "plugin": None, "name": None, "version": None, "state": None, "pro": [], "others": []}
    if isinstance(plugins, list):
        found = []
        for p in plugins:
            slug = p["plugin"].split("/")[0]
            if slug in SUITE_SLUGS:
                found.append({"adapter": SUITE_SLUGS[slug], "plugin": p["plugin"] + ".php", "name": SUITE_NAMES[SUITE_SLUGS[slug]], "version": p.get("version")})
            elif slug in GENERIC_SUITES:
                found.append({"adapter": "generic", "plugin": p["plugin"] + ".php", "name": p.get("name"), "version": p.get("version")})
            if slug in PRO_SLUGS:
                pro.append({"plugin": p["plugin"] + ".php", "version": p.get("version")})
        if found:
            seo.update(found[0], state="active", pro=pro, others=found[1:])
    else:
        ev, version = suite_evidence(post, namespaces, rest_post)
        if not ev:
            ev_home, v2 = suite_evidence(home, namespaces, None)
            ev, version = ev_home, version or v2
        # SiteSEO has no marker beyond its sitemap stylesheet.
        if not ev:
            sm = fetch(base + "/sitemaps.xml", follow=False)
            if sm["status"] == 200 and "/sitemaps.xsl" in sm["body"]:
                ev["siteseo"] = ["sitemaps.xml stylesheet"]
        if ev:
            ranked = sorted(ev.items(), key=lambda kv: -len(kv[1]))
            seo.update(adapter=ranked[0][0], name=SUITE_NAMES[ranked[0][0]], version=version, state="active", evidence=ranked[0][1])
            seo["others"] = [{"adapter": a, "name": SUITE_NAMES[a], "evidence": w} for a, w in ranked[1:]]
        unknown.append("seo.pro (paid add-ons are not visible without REST plugin access)")
    if seo["others"]:
        conflict("multiple-seo-suites", "critical", ["seo-writes", "schema-writes"], "Signals from " + ", ".join([seo["name"]] + [o["name"] for o in seo["others"]]))
    if seo["adapter"] == "generic":
        conflict("unknown-seo-suite", "high", ["seo-writes", "schema-writes"], f"{seo['name']} has no adapter")

    # Sitemap, robots.txt, llms.txt.
    sitemap = {"owner": None, "url": None, "status": None}
    candidates = ([SITEMAP_URLS[seo["adapter"]]] if seo["adapter"] in SITEMAP_URLS else []) + ["/wp-sitemap.xml", "/sitemap_index.xml", "/sitemap.xml", "/sitemaps.xml"]
    for path in dict.fromkeys(candidates):
        r = fetch(base + path, follow=False)
        if r["status"] == 200 and "<" in r["body"][:200]:
            owner = "core" if path == "/wp-sitemap.xml" else (seo["adapter"] if path == SITEMAP_URLS.get(seo["adapter"]) else "unknown")
            sitemap = {"owner": owner, "url": path, "status": 200}
            break
    if not sitemap["url"]:
        sitemap["owner"] = "none"
    robots = fetch(base + "/robots.txt")
    llms = fetch(base + "/llms.txt", follow=False)
    seo["sitemap"] = sitemap
    seo["robots_txt"] = {"physical": None, "status": robots["status"], "sitemap_lines": re.findall(r"(?im)^sitemap:\s*(\S+)", robots["body"] or "")}
    seo["llms_txt"] = {"physical": None, "status": llms["status"]}
    seo["redirects"] = {"owner": "unknown"}
    unknown += ["seo.robots_txt.physical", "seo.redirects"]

    if any("noindex" in r.lower() for r in home["robots"]):
        conflict("search-engines-discouraged", "critical", [], "The home page is noindex (Settings > Reading 'Discourage search engines', or a suite setting)")

    # WooCommerce.
    woo = {"active": "wc/store/v1" in namespaces or any(g.startswith("WooCommerce") for g in home["generator"])}
    if woo["active"]:
        woo["version"] = next((g.split()[-1] for g in home["generator"] if g.startswith("WooCommerce")), None)
        prods, _ = get_json(base + "/wp-json/wc/store/v1/products?per_page=1")
        woo["product_schema_owner"] = "unknown"
        woo["product_schema_evidence"] = None
        woo["product_schema_blocks"] = None
        woo["coming_soon"] = None
        if isinstance(prods, list) and prods:
            purl = prods[0].get("permalink")
            pr = fetch(purl)
            woo["coming_soon"] = "woocommerce-coming-soon" in pr["body"]
            pa = analyze(pr["body"], purl)
            if len(pa["description"]) > 1:
                dup_desc.append(purl)
            owners = ["woocommerce" if b["emitter"] == "plain" else b["emitter"] for b in pa["jsonld"] if {"Product", "ProductGroup"} & set(b["types"])]
            woo.update(product_schema_owner=owners[0] if owners else "none", product_schema_evidence="rendered", product_schema_blocks=len(owners), product_schema_url=purl)
            if woo["coming_soon"]:
                conflict("woocommerce-coming-soon", "critical", [], "WooCommerce 'Coming soon' mode is on for store pages")
                woo["product_schema_owner"] = "unknown"
            elif len(owners) > 1 or (owners and "Product" in pa["microdata"]):
                conflict("multiple-product-schema", "high", ["schema-writes"], "Product markup from: " + ", ".join(dict.fromkeys(owners + (["theme microdata"] if "Product" in pa["microdata"] else []))))
            elif not owners:
                conflict("no-product-schema", "medium", [], f"No Product JSON-LD on {purl}")
        else:
            unknown.append("woocommerce.product_schema_owner (Store API returned no products)")

    # Builders.
    body = home_r["body"] + (fetch(post_url)["body"] if post_url else "")
    builders = {"active": [], "versions": {}, "seo_output": {"bricks": None, "divi": None}}
    m = re.search(r'content="Elementor ([\d.]+)', body)
    if m or "elementor-kit-" in body:
        builders["active"].append("elementor")
        builders["versions"]["elementor"] = m.group(1) if m else None
        builders["versions"]["elementor-pro"] = "present" if "/plugins/elementor-pro/" in body else None
    if "brxe-" in body or "/themes/bricks/" in body:
        builders["active"].append("bricks")
    if "et_pb_" in body or "/themes/Divi/" in body or "/plugins/divi-builder/" in body:
        builders["active"].append("divi")
    if "/themes/flatsome/" in body:
        builders["active"].append("flatsome")
    builders["usage"] = None
    unknown.append("builders.usage (needs WP-CLI)")

    # Theme.
    bc = home["body_class"]
    template = (re.search(r"\bwp-theme-([a-z0-9_-]+)", bc) or re.search(r"/wp-content/themes/([^/]+)/", home_r["body"]) or [None, None])[1]
    child = (re.search(r"\bwp-child-theme-([a-z0-9_-]+)", bc) or [None, None])[1]
    theme = {"adapter": THEME_ADAPTERS.get((template or "").lower(), "generic"), "stylesheet": child or template, "template": template,
             "name": None, "version": None, "child": bool(child), "block_theme": None,
             "schema": {"emits": "unknown", "switch": None, "enabled": None}, "breadcrumbs": {"source": "unknown"}, "notes": []}
    if isinstance(themes, list) and themes:
        t = themes[0]
        theme.update(stylesheet=t.get("stylesheet"), template=t.get("template"), version=t.get("version"),
                     name=(t.get("name") or {}).get("rendered") if isinstance(t.get("name"), dict) else t.get("name"))
        theme["adapter"] = THEME_ADAPTERS.get((theme["template"] or "").lower(), "generic")
        theme["child"] = theme["stylesheet"] != theme["template"]
    elif template:
        css = fetch(f"{base}/wp-content/themes/{template}/style.css")
        mv = re.search(r"(?im)^\s*Version:\s*(\S+)", css["body"] or "")
        mn = re.search(r"(?im)Theme Name:\s*(.+?)\s*$", css["body"] or "")
        theme["version"] = mv.group(1) if mv else None
        theme["name"] = mn.group(1).strip() if mn else None
    theme["schema"]["emits"] = "microdata" if post["microdata"] else ("none" if theme["adapter"] in NO_SCHEMA_THEMES else "none-seen")
    theme["rendered"] = {"url": post_url or url, "microdata": post["microdata"], "h1": post["h1"], "jsonld": [{"emitter": b["emitter"], "types": b["types"]} for b in post["jsonld"]]}
    if post["microdata"] and post["jsonld"] and seo["adapter"] != "none":
        conflict("theme-schema-duplicate", "medium", ["schema-writes"], f"Theme microdata ({', '.join(post['microdata'][:6])}) next to the {seo['name']} JSON-LD graph")
    if theme["adapter"] == "hello-elementor" and not dup_desc and woo.get("active"):
        # Hello only prints its tag when the page has an excerpt; sample a product with a short description.
        prods, _ = get_json(base + "/wp-json/wc/store/v1/products?per_page=20")
        with_excerpt = [p for p in prods if p.get("short_description")] if isinstance(prods, list) else []
        if with_excerpt:
            purl = with_excerpt[0]["permalink"]
            if len(analyze(fetch(purl)["body"], purl)["description"]) > 1:
                dup_desc.append(purl)
    if dup_desc and seo["adapter"] != "none":
        who = "Hello Elementor's excerpt meta description" if theme["adapter"] == "hello-elementor" else "a second source"
        conflict("theme-seo-output", "high", [], f"Two <meta name=\"description\"> tags on {', '.join(dup_desc)}: {seo['name']} and {who}")
    if theme["adapter"] == "oceanwp" and post["h1"] == ["Blog"]:
        theme["notes"].append('Single posts print "Blog" as the H1 (OceanWP theme_mod ocean_blog_single_page_header_title).')

    blocked = {b for c in conflicts for b in c["blocks"]}
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": source,
        "site": {"home": base + "/", "environment": "unknown", "wp_version": wp_version, "php_version": None, "multisite": None,
                 "blog_public": None, "permalinks": None, "is_wordpress": is_wp},
        "seo": seo,
        "woocommerce": woo,
        "builders": builders,
        "theme": theme,
        "other": {"active_plugins": [p["plugin"] for p in plugins] if isinstance(plugins, list) else None},
        "conflicts": conflicts,
        # URL and REST access never write builder content or options; SEO meta writes depend on the adapter's REST notes.
        "writes": {"seo": source == "rest" and "seo-writes" not in blocked and seo["adapter"] != "none", "schema": False, "content": source == "rest", "robots": False, "redirects": False},
        "unknown": unknown,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(json.dumps(detect(sys.argv[1]), indent=2, ensure_ascii=False))
