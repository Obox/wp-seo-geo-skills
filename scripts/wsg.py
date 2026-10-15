"""Shared helpers for the pack's Python scripts. Standard library only, read-only.

Imported by crawl.py, page_check.py, site_audit.py, meta_audit.py, link_graph.py, drift.py,
keyword_map.py, sitemap_check.py, schema_check.py, and content_brief.py. Not a CLI.
"""
import concurrent.futures
import json
import os
import re
import shlex
import subprocess
import time
import urllib.parse
from pathlib import Path

from fetch import analyze, fetch

HERE = Path(__file__).resolve().parent
OUT_DIR = Path(os.environ.get("WP_SEO_GEO_DIR", ".wp-seo-geo"))
RESULT_BEGIN = "-----BEGIN WP-SEO-GEO RESULT-----"
RESULT_END = "-----END WP-SEO-GEO RESULT-----"
SITEMAP_CANDIDATES = ["/sitemap_index.xml", "/sitemap.xml", "/sitemaps.xml", "/wp-sitemap.xml"]
LOC = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\s\]]+)", re.I)


# --------------------------------------------------------------------------- WP-CLI

def run_php(wp_cmd, script, *args, timeout=600):
    """Pipe scripts/<script> to `wp eval-file -` and return the JSON between the RESULT markers.

    Works locally (`wp --path=...`) and over SSH (`wp --ssh=...`) because the script travels on stdin.
    """
    cmd = shlex.split(wp_cmd) + ["eval-file", "-"] + [str(a) for a in args]
    env = dict(os.environ)
    env.setdefault("WP_CLI_PHP_ARGS", "-d memory_limit=512M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
    p = subprocess.run(cmd, input=(HERE / script).read_text(), capture_output=True, text=True, env=env, timeout=timeout)
    out = p.stdout + "\n" + p.stderr
    if RESULT_BEGIN not in out:
        raise RuntimeError(f"{script}: no result markers. stderr tail: {p.stderr[-800:]}")
    return json.loads(out.split(RESULT_BEGIN, 1)[1].split(RESULT_END, 1)[0])


def stored_meta(wp_cmd, objects):
    """objects: list of {'kind': 'post'|'term', 'id': int}. Returns {('post', 5): fields, ...} via seo_meta.php get."""
    out = {}
    for kind in ("post", "term"):
        ids = [o["id"] for o in objects if o.get("kind") == kind and o.get("id")]
        for i in range(0, len(ids), 50):
            chunk = ids[i:i + 50]
            try:
                res = run_php(wp_cmd, "seo_meta.php", "get", kind, ",".join(map(str, chunk)))
            except RuntimeError as e:
                return {"error": str(e)}
            if "error" in res:
                return {"error": res["error"]}
            for row in res.get("rows", []):
                out[(kind, int(row["target"].split()[1]))] = row["fields"]
    return out


# --------------------------------------------------------------------------- URLs and sitemaps

def base_of(url):
    u = urllib.parse.urlparse(url if "://" in url else "https://" + url)
    return f"{u.scheme}://{u.netloc}"


def norm(url):
    """Comparable form: no scheme, no fragment, no trailing slash, lowercase host."""
    u = urllib.parse.urlparse(url or "")
    path = u.path.rstrip("/") or ""
    q = ("?" + u.query) if u.query else ""
    return f"{u.netloc.lower()}{path}{q}"


def host_slug(url):
    return urllib.parse.urlparse(url).netloc.replace(":", "_") or "site"


def sitemap_discover(base, robots_txt=None):
    """Find the sitemap index. Returns dict(index, source, children[{url, urls, status}], urls, unlisted)."""
    candidates = []
    if robots_txt:
        candidates += re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots_txt)
    candidates += [base + p for p in SITEMAP_CANDIDATES]
    seen = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        r = fetch(cand)
        if r["error"] or r["status"] != 200 or "<loc" not in r["body"].lower():
            continue
        body = r["body"]
        res = {"index": cand, "final": r["url"], "source": sitemap_source(body, r["url"]), "children": [], "urls": [], "unlisted": []}
        if "<sitemapindex" in body.lower():
            kids = [u.replace("&amp;", "&") for u in LOC.findall(body)]
            extra = []
            for t in ("page", "post", "product", "product_cat"):
                u = f"{base}/{t}-sitemap.xml"
                if u not in kids and not any(re.search(rf"[/_-]{t}[-_]?sitemap", k) for k in kids):
                    extra.append(u)
            for k in kids + extra:
                cr = fetch(k, follow=False)
                if cr["status"] != 200 or "<urlset" not in cr["body"].lower():
                    if k in kids:
                        res["children"].append({"url": k, "status": cr["status"], "urls": 0})
                    continue
                locs = [u.replace("&amp;", "&") for u in LOC.findall(cr["body"])]
                res["children"].append({"url": k, "status": 200, "urls": len(locs), "lastmod": "<lastmod" in cr["body"].lower(), "listed": k in kids})
                if k in extra:
                    res["unlisted"].append(k)
                res["urls"] += locs
        else:
            res["urls"] = [u.replace("&amp;", "&") for u in LOC.findall(body)]
            res["children"].append({"url": cand, "status": 200, "urls": len(res["urls"]), "listed": True})
        res["urls"] = list(dict.fromkeys(res["urls"]))
        return res
    return {"index": None, "source": None, "children": [], "urls": [], "unlisted": []}


SITEMAP_STYLESHEETS = (("sitemaps_xsl.xsl", "seopress"), ("/sitemaps.xsl", "siteseo"), ("sitemap-stylesheet.xsl", "surerank"),
                       ("/sitemap.xsl", "seo-framework"))


def sitemap_source(body, url):
    b = body[:3000].lower()
    for needle, who in SITEMAP_STYLESHEETS:
        if needle in b and (who != "seo-framework" or "/sitemap.css" in b):
            return who
    for needle, who in (("yoast", "yoast"), ("rank math", "rankmath"), ("rank-math", "rankmath"), ("all in one seo", "aioseo"),
                        ("seopress", "seopress"), ("siteseo", "siteseo"), ("surerank", "surerank"), ("the seo framework", "seo-framework"),
                        ("slim seo", "slim-seo"), ("slim-seo", "slim-seo"), ("wp-sitemap", "core")):
        if needle in b:
            return who
    if "wp-sitemap" in url:
        return "core"
    return "unknown"


def sample_urls(urls, limit, home=None):
    """Spread a sample across child sitemaps / path prefixes so one post type does not fill it."""
    if len(urls) <= limit:
        return list(urls)
    groups = {}
    for u in urls:
        seg = urllib.parse.urlparse(u).path.strip("/").split("/")[0] if "/" in urllib.parse.urlparse(u).path.strip("/") else "_root"
        groups.setdefault(seg, []).append(u)
    out = [home] if home and home in urls else []
    while len(out) < limit and any(groups.values()):
        for g in list(groups):
            if groups[g]:
                u = groups[g].pop(0)
                if u not in out:
                    out.append(u)
            if len(out) >= limit:
                break
    return out


# --------------------------------------------------------------------------- crawl

def page_record(url, ua="default"):
    """Fetch and reduce one page to the fields every analyzer uses."""
    r = fetch(url, ua=ua)
    rec = {"url": url, "final_url": r["url"], "status": r["status"], "error": r["error"],
           "redirects": [c["status"] for c in r["redirects"]], "x_robots": r["headers"].get("x-robots-tag")}
    if r["error"] or "html" not in r["headers"].get("content-type", ""):
        return rec
    a = analyze(r["body"], r["url"])
    blocks = a["text_blocks"]
    rec.update({
        "title": a["title"], "title_count": a["title_count"], "description": a["description"], "robots": a["robots"],
        "canonical": a["canonical"], "h1": a["h1"], "headings": [(h["level"], h["text"]) for h in a["headings"]][:80],
        "word_count": a["word_count"], "lang": a["lang"], "hreflang": a["hreflang"], "modified": a["modified"], "published": a["published"],
        "og_title": (a["og"]["og:title"] or [None])[0], "og_image": (a["og"]["og:image"] or [None])[0],
        "jsonld": [{"emitter": b["emitter"], "types": b["types"], "valid": b["valid_json"]} for b in a["jsonld"]],
        "microdata": a["microdata"], "images": len(a["images"]), "images_missing_alt": a["images_missing_alt"],
        "links": [{"href": l["href"], "text": l["text"][:120], "chrome": l["chrome"], "rel": l["rel"]} for l in a["links"]["internal"]],
        "external_links": len(a["links"]["external"]), "body_class": a["body_class"],
        "text_sample": " ".join(b["text"] for b in blocks if not b["type"].startswith("h"))[:6000],
    })
    return rec


def crawl(urls, workers=4, delay=0.0, ua="default", progress=None):
    out = []
    def one(u):
        if delay:
            time.sleep(delay)
        return page_record(u, ua)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for i, rec in enumerate(ex.map(one, urls)):
            out.append(rec)
            if progress:
                progress(i + 1, len(urls))
    return out


def check_links(snapshot, cap=300, workers=4, include_chrome=False):
    """Status of every internal link target found in crawled pages.

    Targets already crawled reuse their recorded status. Returns {norm_target: {url, status, final, sources: [...]}}.
    """
    crawled = {}
    for p in snapshot["pages"]:
        crawled[norm(p["url"])] = {"status": p.get("status"), "final": p.get("final_url"), "redirects": p.get("redirects") or []}
    targets = {}
    for p in snapshot["pages"]:
        for l in p.get("links") or []:
            if l.get("chrome") and not include_chrome:
                continue
            href = l["href"].split("#")[0]
            if not href or re.search(r"/wp-(admin|login|json)|/feed/?$|\?add-to-cart=|/cart/\?|\.(jpg|jpeg|png|gif|webp|svg|pdf|zip)$", href, re.I):
                continue
            n = norm(href)
            t = targets.setdefault(n, {"url": href, "sources": []})
            if len(t["sources"]) < 20:
                t["sources"].append({"page": p["final_url"], "text": l.get("text", "")})
    todo = [n for n in targets if n not in crawled][:cap]

    def head(n):
        r = fetch(targets[n]["url"], method="GET", max_bytes=2000)
        return n, {"status": r["status"], "final": r["url"], "redirects": [c["status"] for c in r["redirects"]], "error": r["error"]}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for n, res in ex.map(head, todo):
            crawled[n] = res
    for n, t in targets.items():
        t.update(crawled.get(n, {"status": None, "unchecked": True}))
    return targets


# --------------------------------------------------------------------------- text

STOP = set("""a an the and or but of to in on for with at by from as is are was were be been it its this that these those
your you our we us i my me how what why when where which who whom do does did can will just than then so not no yes
vs versus into over under about best top guide review reviews 2024 2025 2026 2027""".split())


def tokens(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [stem(w) for w in words if w not in STOP and len(w) > 1]


def stem(w):
    for suf in ("ings", "ing", "ies", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a and b else 0.0


# Approximate Arial widths in px at Google's desktop title size (20px) and snippet size (14px).
_NARROW = set("iljtf.,;:'!|I ")
_WIDE = set("mwMW@")


def pixel_width(text, size=20):
    w = 0.0
    for ch in text or "":
        if ch in _NARROW:
            w += 0.28
        elif ch in _WIDE:
            w += 0.83
        elif ch.isupper() or ch.isdigit():
            w += 0.65
        else:
            w += 0.52
    return round(w * size)


# --------------------------------------------------------------------------- output

def save_json(data, prefix, url):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{prefix}-{host_slug(url)}-{time.strftime('%Y%m%d-%H%M')}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return path


def load_json(path):
    return json.loads(Path(path).read_text())


def finding(severity, title, url=None, evidence=None, owner=None, fix=None, code=None):
    f = {"severity": severity, "title": title}
    for k, v in (("code", code), ("url", url), ("evidence", evidence), ("owner", owner), ("fix", fix)):
        if v not in (None, "", []):
            f[k] = v
    return f


SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "review": 4, "info": 5}


def sort_findings(fs):
    return sorted(fs, key=lambda f: SEVERITY_ORDER.get(f["severity"], 9))
