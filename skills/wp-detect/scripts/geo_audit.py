#!/usr/bin/env python3
"""GEO readiness score for a WordPress site: how ready its pages are to be fetched, understood, and cited by AI
answer engines. Read-only. Orchestrates ai_crawlers.py, llmstxt.py, and citability.py over a sitemap sample and adds
schema and E-E-A-T signals.

  python3 geo_audit.py https://example.com
  python3 geo_audit.py https://example.com --wp "wp --path=/srv/site" --sample 10
  python3 geo_audit.py https://example.com --measurement .wp-seo-geo/panel-example.com.json   # adds brand + platform

Weighted model (upstream geo-audit): citability 25, brand 20, E-E-A-T 20, technical 15, schema 10, platform 10.
The overall score is renormalized over the categories actually measured. Brand and platform come only from observed
answer-engine results (geo_panel.py output via --measurement); without it they are "not measured", never guessed.
Every number is an estimate from public HTML and the pack's heuristics, not a ranking or citation forecast.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

import wsg
from fetch import analyze, fetch

HERE = Path(__file__).resolve().parent
WEIGHTS = {"citability": 25, "brand": 20, "eeat": 20, "technical": 15, "schema": 10, "platform": 10}
ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle", "TechArticle", "HowTo"}
ORG_TYPES = {"Organization", "LocalBusiness", "Corporation", "OnlineStore", "Store", "Person"}


def run(script, *args):
    p = subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True, timeout=900)
    if p.returncode != 0:
        raise RuntimeError(f"{script}: {p.stderr[-400:]}")
    return json.loads(p.stdout)


def types_of(data):
    out = set()

    def walk(x):
        if isinstance(x, dict):
            t = x.get("@type")
            for v in (t if isinstance(t, list) else [t]):
                if isinstance(v, str):
                    out.add(v)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return out


def find_key(data, key):
    if isinstance(data, dict):
        if key in data and data[key]:
            return data[key]
        for v in data.values():
            r = find_key(v, key)
            if r:
                return r
    elif isinstance(data, list):
        for v in data:
            r = find_key(v, key)
            if r:
                return r
    return None


def merge(findings):
    """One finding per code; per-page repeats become a URL list."""
    by, out = {}, []
    for f in findings:
        k = f.get("code") or f["title"]
        if k not in by:
            by[k] = dict(f, urls=[f["url"]] if f.get("url") else [])
            out.append(by[k])
        elif f.get("url") and f["url"] not in by[k]["urls"]:
            by[k]["urls"].append(f["url"])
    for f in out:
        if len(f["urls"]) > 1:
            f["title"] = f"{f['title']} ({len(f['urls'])} pages)"
            f.pop("evidence", None)
        else:
            f.pop("urls")
    return out


def kind(url, body_class):
    bc = body_class or ""
    if re.search(r"\bsingle-product\b", bc):
        return "product"
    if re.search(r"\bsingle-post\b|\bsingle-format", bc):
        return "article"
    if re.search(r"\bhome\b", bc) and urllib.parse.urlparse(url).path in ("", "/"):
        return "home"
    if re.search(r"\b(?:archive|tax-|category|tag)\b", bc):
        return "archive"
    return "page"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--wp")
    ap.add_argument("--sample", type=int, default=8, help="pages sampled from the sitemap (home always included)")
    ap.add_argument("--measurement", help="geo_panel.py output with observed answer-engine results")
    ap.add_argument("--no-ua-probe", action="store_true")
    args = ap.parse_args()
    base = wsg.base_of(args.url)
    F, not_checked, cats = [], [], {}
    wp = ["--wp", args.wp] if args.wp else []

    robots = fetch(base + "/robots.txt")
    sm = wsg.sitemap_discover(base, robots["body"] if robots["status"] == 200 else None)
    urls = sm.get("urls") or []
    sample = wsg.sample_urls(urls, args.sample, base + "/") if urls else [base + "/"]
    if base + "/" not in sample and wsg.norm(base + "/") not in {wsg.norm(u) for u in sample}:
        sample = [base + "/"] + sample[: args.sample - 1]

    # Pages
    pages = []
    for u in sample:
        r = fetch(u)
        if r["status"] != 200 or "html" not in r["headers"].get("content-type", ""):
            pages.append({"url": u, "status": r["status"]})
            continue
        a = analyze(r["body"], r["url"])
        data = a["jsonld_data"]
        pages.append({"url": u, "status": 200, "kind": kind(u, a["body_class"]), "words": a["word_count"], "types": sorted(types_of(data)),
                      "author": bool(find_key(data, "author")) or bool(re.search(r'rel=["\']author["\']|class=["\'][^"\']*\b(?:author|byline)\b', r["body"][:300000], re.I)),
                      "dates": bool(a["published"] or a["modified"] or find_key(data, "datePublished")),
                      "same_as": find_key(data, "sameAs"), "external_links": len([l for l in a["links"]["external"] if not l["chrome"]]),
                      "robots": a["robots"]})
    ok = [p for p in pages if p.get("status") == 200]

    # Technical (15): crawler access, rendering, indexability, sitemap, llms.txt
    try:
        crawl = run("ai_crawlers.py", base, *wp, *(["--no-ua-probe"] if args.no_ua_probe else []))
    except RuntimeError as e:
        crawl = None
        not_checked.append(f"AI crawler access: {e}")
    try:
        llms = run("llmstxt.py", base, *wp)
    except RuntimeError as e:
        llms = None
        not_checked.append(f"llms.txt: {e}")
    tech = {}
    if crawl:
        bots = {c["token"]: c for c in crawl["crawlers"]}
        search = [c for c in crawl["crawlers"] if c["purpose"] == "search"]
        tech["ai_search_access"] = round(35 * sum(1 for c in search if c["robots"] == "allowed") / max(len(search), 1))
        engines = [bots[t] for t in ("Googlebot", "Bingbot") if t in bots]
        tech["engine_access"] = round(25 * sum(1 for c in engines if c["robots"] == "allowed") / max(len(engines), 1))
        if any(p["blocked"] for p in crawl.get("ua_probe", [])):
            tech["ai_search_access"] = max(0, tech["ai_search_access"] - 15)
        F += [f for f in crawl["findings"] if f["severity"] in ("critical", "high", "medium")]
    if ok:
        tech["rendering"] = round(20 * sum(1 for p in ok if p["words"] >= 150) / len(ok))
        thin = [p["url"] for p in ok if p["words"] < 150 and p["kind"] in ("article", "product", "page")]
        if thin:
            F.append(wsg.finding("medium", "Pages with under 150 words of text in the served HTML (thin, or built by JavaScript that AI crawlers do not run)",
                                 thin[0], thin[:6], "content or theme", code="geo-thin-html"))
    tech["sitemap"] = 10 if sm.get("index") else 0
    if llms:
        codes = {f["code"] for f in llms["findings"]}
        tech["llms_txt"] = 3 if "llms-missing" in codes else 0 if codes & {"llms-soft-404", "llms-no-h1", "llms-error"} else 6 if codes & {"llms-link-broken", "llms-link-noindex", "llms-no-links"} else 10
        F += [f for f in llms["findings"] if f["severity"] in ("high", "medium")]
    if tech:
        possible = {"ai_search_access": 35, "engine_access": 25, "rendering": 20, "sitemap": 10, "llms_txt": 10}
        cats["technical"] = {"score": round(100 * sum(tech.values()) / sum(possible[k] for k in tech)), "components": tech, "max": {k: possible[k] for k in tech}}

    # Schema (10)
    if ok:
        home = next((p for p in ok if wsg.norm(p["url"]) == wsg.norm(base + "/")), ok[0])
        arts = [p for p in ok if p["kind"] == "article"]
        prods = [p for p in ok if p["kind"] == "product"]
        sc = {"organization": 30 if set(home["types"]) & ORG_TYPES else 0, "website": 10 if "WebSite" in home["types"] else 0,
              "same_as": 10 if home.get("same_as") else 0}
        poss = {"organization": 30, "website": 10, "same_as": 10}
        if arts:
            sc["article"] = round(25 * sum(1 for p in arts if set(p["types"]) & ARTICLE_TYPES) / len(arts))
            poss["article"] = 25
        if prods:
            sc["product"] = round(25 * sum(1 for p in prods if "Product" in p["types"]) / len(prods))
            poss["product"] = 25
        sc["breadcrumb"] = round(15 * sum(1 for p in ok if "BreadcrumbList" in p["types"]) / len(ok))
        poss["breadcrumb"] = 15
        cats["schema"] = {"score": round(100 * sum(sc.values()) / sum(poss.values())), "components": sc, "max": poss}
        if not sc["organization"]:
            F.append(wsg.finding("medium", "No Organization, LocalBusiness, or Person entity on the home page (AI answers use it to identify the brand)", home["url"], home["types"], "seo-suite", code="geo-no-entity"))
        if not sc["same_as"]:
            F.append(wsg.finding("low", "No sameAs links from the site entity to its official profiles", home["url"], owner="seo-suite", code="geo-no-sameas"))

    # E-E-A-T (20)
    if ok:
        paths = [urllib.parse.urlparse(u).path.lower() for u in urls] or [urllib.parse.urlparse(p["url"]).path.lower() for p in ok]
        has = lambda rx: any(re.search(rx, p) for p in paths)
        ee = {"about_page": 20 if has(r"/(about|about-us|our-story|who-we-are)/?$") else 0,
              "contact_page": 15 if has(r"/(contact|contact-us)/?$") else 0,
              "privacy_page": 5 if has(r"privacy") else 0}
        poss = {"about_page": 20, "contact_page": 15, "privacy_page": 5}
        content = [p for p in ok if p["kind"] in ("article", "page")] or ok
        arts = [p for p in ok if p["kind"] == "article"]
        if arts:
            ee["author_bylines"] = round(25 * sum(1 for p in arts if p["author"]) / len(arts))
            ee["dates"] = round(15 * sum(1 for p in arts if p["dates"]) / len(arts))
            poss.update({"author_bylines": 25, "dates": 15})
        ee["outbound_sources"] = round(10 * sum(1 for p in content if p["external_links"] > 0) / len(content))
        ee["author_archives"] = 10 if has(r"/author/[^/]+/?$") else 0
        poss.update({"outbound_sources": 10, "author_archives": 10})
        cats["eeat"] = {"score": round(100 * sum(ee.values()) / sum(poss.values())), "components": ee, "max": poss}
        if not ee["about_page"]:
            F.append(wsg.finding("medium", "No About page found in the sitemap", base, owner="content", code="geo-no-about"))
        if arts and ee.get("author_bylines", 0) < 25:
            F.append(wsg.finding("medium", "Articles without a visible or structured author", base, [p["url"] for p in arts if not p["author"]][:5], "theme or seo-suite", code="geo-no-author"))
        not_checked.append("E-E-A-T is structural only (pages, bylines, dates, outbound links); expertise and accuracy need a human read")

    # Citability (25)
    cit_urls = [p["url"] for p in ok if p["kind"] in ("article", "product", "page", "home")][: args.sample]
    if cit_urls:
        try:
            cit = run("citability.py", *cit_urls)
            avg = cit["site"].get("average")
            if avg is not None:
                cats["citability"] = {"score": round(avg), "components": {"pages_scored": cit["site"]["scored"],
                                      "weakest": [{"url": p["url"], "average": p["summary"].get("average")} for p in sorted(
                                          [p for p in cit["pages"] if p["summary"].get("average") is not None], key=lambda p: p["summary"]["average"])[:3]]}}
            F += [f for f in cit["findings"] if f["severity"] in ("high", "medium")]
        except RuntimeError as e:
            not_checked.append(f"citability: {e}")

    # Brand (20) and platform (10): observed data only
    if args.measurement:
        m = wsg.load_json(args.measurement)
        s = m.get("scores", {})
        for k in ("brand", "platform"):
            if s.get(k) is not None:
                cats[k] = {"score": round(s[k]), "components": m.get("summary", {}), "source": f"{args.measurement} ({m.get('collected', 'date unknown')})"}
    for k in ("brand", "platform"):
        if k not in cats:
            not_checked.append(f"{k}: needs observed answer-engine results (wp-geo-measurement, geo_panel.py) — not estimated")

    measured = {k: v for k, v in cats.items()}
    mw = sum(WEIGHTS[k] for k in measured)
    overall = round(sum(WEIGHTS[k] * v["score"] for k, v in measured.items()) / mw) if mw else None
    categories = {k: {"weight": w, **(cats[k] if k in cats else {"score": None, "status": "not measured"})} for k, w in WEIGHTS.items()}
    gaps = sorted(((WEIGHTS[k] * (100 - v["score"]) / 100, k) for k, v in measured.items()), reverse=True)

    out = {"base": base, "label": "Estimated GEO readiness (heuristic, from public HTML; not observed citations)",
           "score": overall, "measured_weight": mw, "of_weight": sum(WEIGHTS.values()), "grade": None if overall is None else
           "A" if overall >= 80 else "B" if overall >= 65 else "C" if overall >= 50 else "D" if overall >= 35 else "F",
           "categories": categories, "priorities": [{"category": k, "points_available": round(g, 1)} for g, k in gaps if g > 0],
           "pages": pages, "findings": wsg.sort_findings(merge(F)), "not_checked": not_checked}
    path = wsg.save_json(out, "geo-audit", base)
    out["saved"] = str(path)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
