#!/usr/bin/env python3
"""Technical SEO audit of a WordPress site from a crawl snapshot plus live WordPress probes. Read-only.

  python3 site_audit.py SNAPSHOT                          # snapshot from crawl.py (URL or --wp)
  python3 site_audit.py SNAPSHOT --wp "wp --path=/srv/site"   # adds WooCommerce indexation findings
  python3 site_audit.py SNAPSHOT --no-probes              # skip the extra HTTP probes (archives, redirects, headers)

Prints JSON findings ordered by severity. Each finding names the owner that fixes it (SEO suite, theme, server,
content, WordPress settings, WooCommerce) so the report can phrase the fix for the active stack.
"""
import argparse
import json
import re
import urllib.parse
from collections import Counter
from pathlib import Path

import wsg
from ai_crawlers import BOTS
from fetch import analyze, fetch

AI_BOTS = [b["token"] for b in BOTS if b["purpose"] != "engine"]


def robots_groups(body):
    """Parse robots.txt into {agent_lower: [(directive, value)]}."""
    groups, agents, last_was_agent = {}, [], False
    for raw in (body or "").splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if not last_was_agent:
                agents = []
            agents.append(v.lower())
            groups.setdefault(v.lower(), [])
            last_was_agent = True
        elif k in ("allow", "disallow"):
            for a in agents:
                groups[a].append((k, v))
            last_was_agent = False
    return groups


def blocked_root(rules):
    dis = [v for k, v in rules if k == "disallow"]
    allow_root = any(v in ("/", "/*") for k, v in rules if k == "allow")
    return "/" in dis and not allow_root


def noindexed(p):
    return "noindex" in (",".join(p.get("robots") or []) + "," + (p.get("x_robots") or "")).lower()


def probe(url, **kw):
    r = fetch(url, **kw)
    a = analyze(r["body"], r["url"]) if r["status"] == 200 and "html" in r["headers"].get("content-type", "") else None
    return r, a


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot")
    ap.add_argument("--wp")
    ap.add_argument("--no-probes", action="store_true")
    ap.add_argument("--link-cap", type=int, default=300)
    args = ap.parse_args()
    snap = wsg.load_json(args.snapshot)
    base = snap["base"]
    home = base + "/"
    F = []
    not_checked = []
    settings = snap.get("settings") or {}
    pages = snap["pages"]

    # ---------------------------------------------------------------- fingerprint conflicts
    fp_path = Path(wsg.OUT_DIR) / f"fingerprint-{wsg.host_slug(base)}.json"
    fp = json.loads(fp_path.read_text()) if fp_path.exists() else None
    if fp:
        for c in fp.get("conflicts") or []:
            F.append(wsg.finding(c["severity"], f"Stack conflict: {c['code']}", evidence=c.get("detail"), owner="see wp-detect", code=c["code"]))
    else:
        not_checked.append("wp-detect fingerprint not found in .wp-seo-geo/; run wp-detect first so conflicts are included")

    # ---------------------------------------------------------------- indexing switches
    if settings.get("blog_public") == 0:
        F.append(wsg.finding("critical", "Search engines discouraged (Settings > Reading)", home, "blog_public = 0", "WordPress settings", "Untick 'Discourage search engines' on a live site", "blog-public-off"))
    hp = next((p for p in pages if wsg.norm(p["url"]) == wsg.norm(home)), None)
    if hp and noindexed(hp):
        F.append(wsg.finding("critical", "Home page is noindex", home, hp.get("robots") or hp.get("x_robots"), "seo-suite", code="home-noindex"))
    ps = settings.get("permalink_structure")
    if ps == "" or (ps is None and any("?p=" in u for u in snap.get("sitemap_urls", [])[:50])):
        F.append(wsg.finding("high", "Plain permalinks (?p=123)", home, "permalink_structure is empty", "WordPress settings", "Settings > Permalinks > Post name, with redirects from the old URLs (the suite's redirect module or a redirect plugin)", "plain-permalinks"))

    # ---------------------------------------------------------------- robots.txt
    rt = snap.get("robots_txt") or {}
    if rt.get("status") != 200:
        F.append(wsg.finding("medium", "robots.txt not served", base + "/robots.txt", f"HTTP {rt.get('status')}", "server", code="robots-missing"))
    else:
        g = robots_groups(rt["body"])
        star = g.get("*", [])
        if blocked_root(star):
            F.append(wsg.finding("critical", "robots.txt blocks the whole site for all crawlers", base + "/robots.txt", "User-agent: * / Disallow: /", "seo-suite", "Remove the rule in the suite's robots.txt editor (or the physical file)", "robots-block-all"))
        for v in [v for k, v in star if k == "disallow"]:
            if re.match(r"^/wp-(content|includes)/?$", v):
                F.append(wsg.finding("medium", "robots.txt blocks theme/plugin assets", base + "/robots.txt", f"Disallow: {v}", "seo-suite", "Google needs CSS and JS to render pages", "robots-blocks-assets"))
        if not re.search(r"(?im)^\s*sitemap:", rt["body"]):
            F.append(wsg.finding("low", "robots.txt has no Sitemap line", base + "/robots.txt", owner="seo-suite", code="robots-no-sitemap"))
        blocked_ai = [b for b in AI_BOTS if blocked_root(g.get(b.lower(), []))]
        if blocked_ai:
            F.append(wsg.finding("info", "AI crawlers blocked in robots.txt (intent check, see wp-ai-crawlers)", base + "/robots.txt", blocked_ai, "seo-suite", code="ai-crawlers-blocked"))
        if settings.get("physical_robots_txt"):
            F.append(wsg.finding("info", "Physical robots.txt file overrides the SEO suite's virtual robots.txt editor", base + "/robots.txt", owner="server", code="robots-physical"))

    # ---------------------------------------------------------------- sitemap
    sm = snap.get("sitemap") or {}
    if not sm.get("index"):
        F.append(wsg.finding("high", "No XML sitemap found", base, "checked robots.txt Sitemap lines and the usual paths", "seo-suite", code="sitemap-missing"))
    for u in sm.get("unlisted") or []:
        F.append(wsg.finding("medium", "Child sitemap not listed in the sitemap index", u, owner="seo-suite", code="sitemap-unlisted-child"))
    for c in sm.get("children") or []:
        if c.get("status") != 200:
            F.append(wsg.finding("high", "Sitemap index lists a child sitemap that does not load", c["url"], f"HTTP {c.get('status')}", "seo-suite", code="sitemap-child-error"))
    pnis = snap.get("published_not_in_sitemap") or []
    posts_missing = [u for u in pnis if not re.search(r"/(category|tag|product-category|product-tag|brand)/", u)]
    if posts_missing:
        F.append(wsg.finding("medium", "Published content missing from the sitemap", posts_missing[:25], f"{len(posts_missing)} URL(s). If they were published recently, the suite's sitemap cache may be stale", "seo-suite", code="sitemap-missing-urls"))
    for p in pages:
        if not p.get("in_sitemap"):
            continue
        if p.get("status") and p["status"] != 200 and not p.get("redirects"):
            F.append(wsg.finding("high", "Sitemap URL returns an error", p["url"], f"HTTP {p['status']}", "seo-suite", code="sitemap-url-error"))
        elif p.get("redirects"):
            F.append(wsg.finding("medium", "Sitemap URL redirects", p["url"], f"-> {p.get('final_url')}", "seo-suite", code="sitemap-url-redirect"))
        elif noindexed(p):
            F.append(wsg.finding("medium", "Noindexed URL listed in the sitemap", p["url"], p.get("robots"), "seo-suite", code="sitemap-noindex"))
        else:
            c = (p.get("canonical") or [None])[0]
            if c and wsg.norm(c) != wsg.norm(p["final_url"]):
                F.append(wsg.finding("medium", "Sitemap URL canonicalizes elsewhere", p["url"], f"canonical {c}", "seo-suite", code="sitemap-noncanonical"))

    money = []
    for p in pages:
        o = p.get("object") or {}
        if p.get("status") != 200 or not noindexed(p) or re.search(r"/(cart|checkout|my-account|basket|account)(/|$)", p.get("final_url") or p["url"]):
            continue
        if o.get("type") in ("product", "product_cat") or o.get("shop") or o.get("front"):
            money.append(p["final_url"])
    if money:
        F.append(wsg.finding("high", "Products, product categories, the shop page, or the front page are noindex", money[:25],
                             f"{len(money)} URL(s). Confirm each is meant to stay out of search; a noindexed money page loses its rankings", "seo-suite", code="money-noindex"))

    # ---------------------------------------------------------------- page-level rollups
    ok = [p for p in pages if p.get("status") == 200 and "title" in p and not noindexed(p)]
    for p in pages:
        if p.get("status") and p["status"] >= 400:
            F.append(wsg.finding("high", "Crawled URL returns an error", p["url"], f"HTTP {p['status']}", "content", code="page-error"))
    no_h1 = [p["final_url"] for p in ok if not p.get("h1")]
    multi_h1 = [p["final_url"] for p in ok if len(p.get("h1") or []) > 1]
    if no_h1:
        F.append(wsg.finding("high", "Pages without an H1", no_h1[:25], f"{len(no_h1)} page(s)", "theme", code="h1-missing"))
    if multi_h1:
        F.append(wsg.finding("medium", "Pages with more than one H1", multi_h1[:25], f"{len(multi_h1)} page(s); run wp-seo-page on one to see whether the theme or the content adds the extra H1", "content", code="h1-multiple"))
    no_canon = [p["final_url"] for p in ok if not p.get("canonical")]
    if no_canon:
        F.append(wsg.finding("medium", "Indexable pages without a canonical", no_canon[:25], f"{len(no_canon)} page(s)", "seo-suite", code="canonical-missing"))
    multi_canon = [p["final_url"] for p in ok if len(set(p.get("canonical") or [])) > 1]
    if multi_canon:
        F.append(wsg.finding("high", "More than one canonical printed", multi_canon[:25], owner="seo-suite", code="canonical-multiple"))
    crawled = {wsg.norm(p["url"]): p for p in pages}
    crawled.update({wsg.norm(p.get("final_url") or p["url"]): p for p in pages})
    broken, elsewhere, probed = [], [], 0
    for p in ok:
        c = (p.get("canonical") or [None])[0]
        if not c or wsg.norm(urllib.parse.urljoin(p["final_url"], c)) == wsg.norm(p["final_url"]):
            continue
        c = urllib.parse.urljoin(p["final_url"], c)
        t = crawled.get(wsg.norm(c))
        if t is None and probed < 15:
            probed += 1
            r = fetch(c, follow=False)
            t = {"status": r["status"], "redirects": r["status"] in (301, 302, 307, 308), "robots": analyze(r["body"]).get("robots") if r["status"] == 200 else []}
        if t is not None and (t.get("status") != 200 or t.get("redirects") or noindexed(t)):
            why = f"HTTP {t.get('status')}" if t.get("status") != 200 else "redirects" if t.get("redirects") else "noindex"
            broken.append(f"{p['final_url']} -> {c} ({why})")
        else:
            elsewhere.append(f"{p['final_url']} -> {c}")
    if broken:
        F.append(wsg.finding("high", "Canonical points to a URL that errors, redirects, or is noindex", broken[:25], f"{len(broken)} page(s); the page drops out of the index and the target cannot take its place",
                             "seo-suite", "Set the canonical to the page itself, or to a live indexable URL, in the SEO suite field", "canonical-broken"))
    if elsewhere:
        F.append(wsg.finding("review", "Canonical points to another URL", elsewhere[:25], f"{len(elsewhere)} page(s). Fine for deliberate duplicates; otherwise this page will not rank itself", "seo-suite", code="canonical-elsewhere"))
    thin = [f"{p['final_url']} ({p.get('word_count')} words)" for p in ok if (p.get("object") or {}).get("type") in ("post", None) and (p.get("word_count") or 0) < 200 and "/category/" not in p["url"] and wsg.norm(p["url"]) != wsg.norm(home)]
    if thin:
        F.append(wsg.finding("review", "Thin indexable pages (under 200 words of readable text)", thin[:25], f"{len(thin)} page(s). Archives and utility pages are excluded", "content", code="thin-pages"))
    alt = sum(p.get("images_missing_alt") or 0 for p in ok)
    if alt:
        F.append(wsg.finding("medium", "Images without alt text", [p["final_url"] for p in ok if p.get("images_missing_alt")][:25], f"{alt} image(s) across sampled pages", "content", code="image-alt"))
    single = {"Organization", "WebSite", "Product", "BreadcrumbList", "Article", "BlogPosting", "FAQPage", "LocalBusiness"}
    dup_schema = Counter()
    for p in ok:
        by = {}
        for b in p.get("jsonld") or []:
            for t in b["types"]:
                by.setdefault(t, set()).add(b["emitter"])
            if not b.get("valid"):
                F.append(wsg.finding("high", "Invalid JSON-LD block", p["final_url"], b["emitter"], b["emitter"], code="jsonld-invalid"))
        for t, es in by.items():
            if t in single and len(es) > 1:
                dup_schema[(t, tuple(sorted(es)))] += 1
    for (t, es), n in dup_schema.items():
        F.append(wsg.finding("high" if t == "Product" else "medium", f"{t} emitted by more than one system", evidence=f"{', '.join(es)} on {n} page(s)", owner="seo-suite", fix="Keep the SEO suite (or the Product owner) and turn off the duplicate through its adapter switch; see wp-schema", code="schema-duplicate"))
    titles = Counter((p.get("title") or "").strip().lower() for p in ok if p.get("title"))
    dups = [t for t, n in titles.items() if n > 1]
    if dups:
        F.append(wsg.finding("high", "Duplicate titles", evidence=f"{len(dups)} title(s) shared by more than one page; details in meta_audit.py", owner="seo-suite", code="title-duplicate"))

    # ---------------------------------------------------------------- hreflang
    hl = [p for p in ok if p.get("hreflang")]
    if hl:
        missing_xd = [p["final_url"] for p in hl if not any((h.get("lang") or "").lower() == "x-default" for h in p["hreflang"])]
        crawled = {wsg.norm(p["final_url"]): p for p in ok}
        nonrecip = []
        for p in hl:
            for h in p["hreflang"]:
                tgt = crawled.get(wsg.norm(h.get("href") or ""))
                if tgt and tgt is not p and not any(wsg.norm(x.get("href") or "") == wsg.norm(p["final_url"]) for x in tgt.get("hreflang") or []):
                    nonrecip.append(f"{p['final_url']} -> {h['href']}")
        if missing_xd:
            F.append(wsg.finding("low", "hreflang without x-default", missing_xd[:10], owner="multilingual plugin", code="hreflang-xdefault"))
        if nonrecip:
            F.append(wsg.finding("medium", "hreflang not reciprocal", nonrecip[:10], owner="multilingual plugin", code="hreflang-reciprocal"))

    # ---------------------------------------------------------------- broken internal links
    links = wsg.check_links(snap, cap=args.link_cap)
    broken = [(t, l) for t, l in links.items() if (l.get("status") or 0) >= 400 or l.get("error")]
    redir = [(t, l) for t, l in links.items() if l.get("redirects") and (l.get("status") or 0) < 400]
    for t, l in broken[:50]:
        F.append(wsg.finding("high", "Broken internal link", l["url"], {"status": l.get("status") or l.get("error"), "linked_from": l["sources"][:5]}, "content", "Fix or remove the link in the source post (wp-internal-links)", "link-broken"))
    if redir:
        F.append(wsg.finding("low", "Internal links that redirect", [f"{l['url']} -> {l.get('final')}" for _, l in redir[:25]], f"{len(redir)} target(s); link straight to the final URL", "content", code="link-redirect"))

    # ---------------------------------------------------------------- live WordPress probes
    if not args.no_probes:
        u = urllib.parse.urlparse(base)
        if u.scheme == "https":
            r = fetch("http://" + u.netloc + "/", follow=False)
            loc = r["headers"].get("location", "")
            if r["status"] == 200:
                F.append(wsg.finding("high", "HTTP version serves the site without redirecting to HTTPS", "http://" + u.netloc + "/", owner="server", code="no-https-redirect"))
            elif r["status"] in (301, 308) and not loc.startswith("https://"):
                F.append(wsg.finding("medium", "HTTP redirects somewhere other than HTTPS", loc, owner="server", code="https-redirect-target"))
            elif r["status"] in (302, 307):
                F.append(wsg.finding("low", "HTTP to HTTPS redirect is temporary (302/307)", loc, owner="server", code="https-redirect-temporary"))
        if not re.match(r"^(localhost|127\.|\d+\.\d+\.\d+\.\d+)", u.netloc):
            alt_host = u.netloc[4:] if u.netloc.startswith("www.") else "www." + u.netloc
            r = fetch(f"{u.scheme}://{alt_host}/", follow=False)
            if r["status"] == 200:
                F.append(wsg.finding("medium", "Both www and non-www serve the site", f"{u.scheme}://{alt_host}/", owner="server", fix="301 one host to the other (WordPress Address setting plus server redirect)", code="host-duplicate"))
        post = next((p for p in ok if (p.get("object") or {}).get("type") == "post") or (p for p in ok if p["final_url"].endswith("/") and p["final_url"].count("/") > 3), None)
        if post and post["final_url"].endswith("/"):
            r = fetch(post["final_url"].rstrip("/"), follow=False)
            if r["status"] == 200:
                F.append(wsg.finding("low", "URL without trailing slash also returns 200", post["final_url"].rstrip("/"), owner="server", code="trailing-slash"))
        r, a = probe(home + "?s=wsg-audit-probe")
        if a and not ("noindex" in ",".join(a["robots"]).lower() or "noindex" in (r["headers"].get("x-robots-tag") or "").lower()):
            F.append(wsg.finding("medium", "Internal search results are indexable", home + "?s=...", a["robots"], "seo-suite", code="search-indexable"))
        r, a = probe(home + "?author=1")
        if r["status"] == 200 and a and wsg.norm(r["url"]) != wsg.norm(home):
            author_noindex = "noindex" in ",".join(a["robots"]).lower()
            single_author = settings.get("authors_with_posts") == 1
            if not author_noindex and single_author:
                F.append(wsg.finding("low", "Author archive indexable on a single-author site (duplicates the blog archive)", r["url"], owner="seo-suite", code="author-archive"))
            if "/author/" in r["url"]:
                F.append(wsg.finding("info", "?author=1 reveals the author slug (often the login name)", r["url"], owner="seo-suite", code="author-enumeration"))
        year = (snap.get("taken") or "2026")[:4]
        r, a = probe(f"{home}{year}/")
        if r["status"] == 200 and a and wsg.norm(r["url"]) != wsg.norm(home) and not ("noindex" in ",".join(a["robots"]).lower()):
            F.append(wsg.finding("low", "Date archives are indexable", r["url"], owner="seo-suite", code="date-archive"))
        if settings.get("attachment_pages") == 1:
            F.append(wsg.finding("medium", "Attachment pages are enabled (thin pages for every upload)", home, "wp_attachment_pages_enabled = 1", "seo-suite", "Use the suite's 'redirect attachments' setting, or turn attachment pages off", "attachment-pages"))
        elif "attachment_pages" not in settings:
            r = fetch(home + "wp-json/wp/v2/media?per_page=1")
            try:
                link = json.loads(r["body"])[0].get("link") if r["status"] == 200 else None
            except (ValueError, IndexError, AttributeError):
                link = None
            if link:
                r2, a2 = probe(link)
                if r2["status"] == 200 and a2 and "attachment" in a2["body_class"] and "noindex" not in ",".join(a2["robots"]).lower():
                    F.append(wsg.finding("medium", "Attachment pages are indexable", link, owner="seo-suite", code="attachment-pages"))
            else:
                not_checked.append("attachment pages (no WP-CLI settings and no public media endpoint)")
        h = fetch(home)["headers"]
        missing = [k for k in ("strict-transport-security", "x-content-type-options", "referrer-policy") if k not in h and not (k == "strict-transport-security" and not base.startswith("https"))]
        if "x-frame-options" not in h and "frame-ancestors" not in h.get("content-security-policy", ""):
            missing.append("x-frame-options or CSP frame-ancestors")
        if missing:
            F.append(wsg.finding("low", "Security headers missing", home, missing, "server", code="security-headers"))
        if hp and hp.get("body_class") is not None:
            r, a = probe(home)
            gen = [g for g in (a or {}).get("generator", []) if g.lower().startswith("wordpress")]
            if gen:
                F.append(wsg.finding("info", "Generator meta exposes the WordPress version", home, gen, "theme", code="generator"))
    else:
        not_checked.append("live probes (HTTPS redirect, host duplicates, archives, search, headers): --no-probes")

    # ---------------------------------------------------------------- shop
    is_shop = "product" in (settings.get("public_post_types") or []) or any("woocommerce" in (p.get("body_class") or "") for p in pages)
    if is_shop and args.wp:
        try:
            idx = wsg.run_php(args.wp, "woo_catalog.php", "indexation")
            seen = {wsg.norm(f.get("url") if isinstance(f.get("url"), str) else "") for f in F if f.get("code") in ("sitemap-noindex", "sitemap-url-redirect", "sitemap-url-error")}
            for f in idx.get("findings", []):
                if "in the sitemap" in f["finding"] and "page" in f["finding"] and wsg.norm(f["url"]) in seen:
                    continue
                F.append(wsg.finding(f["severity"], "Shop: " + f["finding"], f["url"], owner="seo-suite", fix="See wp-ecommerce-seo", code="shop-indexation"))
        except RuntimeError as e:
            not_checked.append(f"shop indexation: {str(e)[:200]}")
    elif is_shop:
        not_checked.append("shop catalog indexation (needs WP-CLI); run wp-ecommerce-seo")

    if snap.get("sample_truncated"):
        not_checked.append(f"only {snap['sampled']} of {snap['sitemap'].get('url_count')} sitemap URLs were crawled (raise --limit)")
    if snap.get("access") != "wp-cli":
        not_checked.append("stored SEO meta, WordPress settings, and content not in the sitemap (snapshot taken without --wp)")

    F = wsg.sort_findings(F)
    print(json.dumps({"base": base, "snapshot": args.snapshot, "pages": len(pages), "summary": dict(Counter(f["severity"] for f in F)),
                      "findings": F, "not_checked": not_checked}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
