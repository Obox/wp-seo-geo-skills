#!/usr/bin/env python3
"""Fetch a URL and extract SEO signals. Standard library only, read-only.

  python3 fetch.py https://example.com/page/            # summary
  python3 fetch.py https://example.com/page/ --json     # full JSON
  python3 fetch.py https://example.com/ --ua gptbot     # fetch as a crawler UA
  python3 fetch.py https://example.com/page/ --text     # readable text blocks only

Rewritten from geo-seo-claude scripts/fetch_page.py (MIT) without requests,
BeautifulSoup, or a browser. JavaScript is not executed: what this sees is
what a non-rendering crawler sees.
"""
import argparse
import gzip
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

USER_AGENTS = {
    "default": "Mozilla/5.0 (compatible; wp-seo-geo-skills/1.0; +https://github.com/wp-seo-geo-skills)",
    "googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "bingbot": "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "gptbot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)",
    "oai-searchbot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot)",
    "chatgpt-user": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot",
    "claudebot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "perplexitybot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
}

# JSON-LD script markers -> emitter. Confirmed in references/verification-matrix.md section 1.
JSONLD_MARKERS = [
    ("class", "yoast-schema-graph", "yoast"),
    ("class", "rank-math-schema", "rankmath"),
    ("class", "aioseo-schema", "aioseo"),
    ("id", "surerank-schema", "surerank"),
    ("id", "slim-seo-schema", "slim-seo"),
    ("id", "website-schema", "seopress"),
]

SKIP_TEXT = {"head", "script", "style", "noscript", "template", "svg", "nav", "header", "footer", "aside", "form", "button", "select"}
BLOCK_TAGS = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "dd", "dt", "blockquote", "figcaption", "summary"}
CHROME = {"nav", "header", "footer", "aside"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def fetch(url, ua="default", timeout=20, max_bytes=5_000_000, follow=True, method="GET", headers=None, auth=None):
    """Return dict(status, url, headers, body, redirects, error). Never raises on HTTP errors."""
    chain = []

    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            chain.append({"status": code, "from": req.full_url, "to": newurl})
            return super().redirect_request(req, fp, code, msg, hdrs, newurl) if follow else None

    h = {"User-Agent": USER_AGENTS.get(ua, ua), "Accept-Encoding": "gzip", "Accept": "*/*"}
    if headers:
        h.update(headers)
    if auth:
        import base64
        h["Authorization"] = "Basic " + base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
    ctx = ssl.create_default_context()
    opener = urllib.request.build_opener(Redirect, urllib.request.HTTPSHandler(context=ctx))
    req = urllib.request.Request(url, headers=h, method=method)
    out = {"url": url, "status": None, "headers": {}, "body": "", "redirects": chain, "error": None}
    try:
        resp = opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        resp = e
    except ssl.SSLError as e:
        out["error"] = f"ssl: {e}"
        return out
    except Exception as e:  # DNS, timeout, refused
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    out["status"] = resp.status if hasattr(resp, "status") else resp.code
    out["url"] = resp.geturl() if hasattr(resp, "geturl") else url
    out["headers"] = {k.lower(): v for k, v in resp.headers.items()}
    raw = resp.read(max_bytes) if method != "HEAD" else b""
    if out["headers"].get("content-encoding") == "gzip":
        try:
            raw = gzip.decompress(raw)
        except (OSError, EOFError):
            # A short read (link checks use max_bytes) can cut a gzip stream
            # before the end marker. Keep the status; the body stays compressed.
            pass
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", out["headers"].get("content-type", ""))
    if m:
        charset = m.group(1)
    out["body"] = raw.decode(charset, errors="replace")
    return out


class SEOParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self.meta = []
        self.links = []
        self.headings = []
        self.images = []
        self.anchors = []
        self.jsonld = []
        self.microdata = []
        self.comments = []
        self.body_class = ""
        self.html_lang = None
        self.blocks = []
        self._stack = []
        self._skip = 0
        self._chrome = 0
        self._cap = None
        self._script = None
        self._anchor = None
        self._buf = []
        self._comment_owner = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag not in VOID:
            self._stack.append(tag)
        if tag == "html":
            self.html_lang = a.get("lang")
        elif tag == "body":
            self.body_class = a.get("class", "")
        elif tag == "title" and self.title is None:
            self._cap = ("title", [])
        elif tag == "meta":
            self.meta.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "img":
            self.images.append({"src": a.get("src") or a.get("data-src", ""), "alt": a.get("alt"), "loading": a.get("loading")})
        elif tag == "a":
            self._anchor = {"href": a.get("href", ""), "rel": a.get("rel", ""), "text": [], "chrome": self._chrome > 0}
        elif tag == "script":
            if "ld+json" in a.get("type", ""):
                emitter = "plain"
                for attr, val, who in JSONLD_MARKERS:
                    if val in a.get(attr, "").split():
                        emitter = who
                        break
                if emitter == "plain" and self._comment_owner:
                    emitter = self._comment_owner
                self._script = {"emitter": emitter, "attrs": {k: a[k] for k in ("id", "class") if k in a}, "text": []}
        if "itemtype" in a:
            self.microdata.append(a["itemtype"].rsplit("/", 1)[-1])
        if tag in SKIP_TEXT:
            self._skip += 1
        if tag in CHROME:
            self._chrome += 1
        if tag in BLOCK_TAGS and not self._skip:
            self._flush()
        if re.fullmatch(r"h[1-6]", tag):
            self._cap = (tag, [])

    def handle_endtag(self, tag):
        if tag == "title" and self._cap and self._cap[0] == "title":
            self.title = " ".join("".join(self._cap[1]).split())
            self._cap = None
        elif self._cap and tag == self._cap[0]:
            text = " ".join("".join(self._cap[1]).split())
            self.headings.append({"level": int(tag[1]), "text": text})
            if not self._skip and text:
                self.blocks.append({"type": tag, "text": text})
            self._cap = None
        elif tag == "a" and self._anchor is not None:
            self._anchor["text"] = " ".join("".join(self._anchor["text"]).split())
            self.anchors.append(self._anchor)
            self._anchor = None
        elif tag == "script" and self._script is not None:
            raw = "".join(self._script.pop("text")).strip()
            try:
                data = json.loads(raw)
            except ValueError:
                data = None
            self._script["types"] = sorted(collect_types(data))
            if self._script["emitter"] == "plain" and "Product" in self._script["types"]:
                # No free suite prints Product in an unmarked tag (verification-matrix.md section 1).
                self._script["emitter"] = "woocommerce"
            self._script["valid_json"] = data is not None
            self._script["data"] = data
            self.jsonld.append(self._script)
            self._script = None
        if tag in BLOCK_TAGS and not self._skip and not re.fullmatch(r"h[1-6]", tag):
            self._flush(tag)
        if tag in SKIP_TEXT and self._skip:
            self._skip -= 1
        if tag in CHROME and self._chrome:
            self._chrome -= 1
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self._script is not None:
            self._script["text"].append(data)
            return
        if self._cap:
            self._cap[1].append(data)
        if self._anchor is not None:
            self._anchor["text"].append(data)
        if not self._skip and not (self._cap and self._cap[0].startswith("h")):
            self._buf.append(data)

    def handle_comment(self, data):
        d = data.strip()
        if len(d) < 300:
            self.comments.append(d)
        # The SEO Framework wraps its head output, including an unmarked JSON-LD tag, in a comment pair.
        if d.startswith("The SEO Framework by"):
            self._comment_owner = "seo-framework"
        elif d.startswith("/ The SEO Framework"):
            self._comment_owner = None

    def _flush(self, tag="p"):
        text = " ".join("".join(self._buf).split())
        self._buf = []
        if len(text) > 1:
            self.blocks.append({"type": tag if tag in BLOCK_TAGS else "p", "text": text})


def collect_types(node, out=None):
    out = set() if out is None else out
    if isinstance(node, dict):
        t = node.get("@type")
        for v in (t if isinstance(t, list) else [t]):
            if isinstance(v, str):
                out.add(v)
        for v in node.values():
            collect_types(v, out)
    elif isinstance(node, list):
        for v in node:
            collect_types(v, out)
    return out


def meta_value(meta, key):
    vals = []
    for m in meta:
        if m.get("name", "").lower() == key or m.get("property", "").lower() == key:
            vals.append(m.get("content", ""))
    return vals


def analyze(html, base_url=""):
    p = SEOParser()
    p.feed(html)
    p._flush()
    host = urllib.parse.urlparse(base_url).netloc
    internal, external = [], []
    for a in p.anchors:
        href = urllib.parse.urljoin(base_url, a["href"]) if base_url else a["href"]
        if not href.startswith("http"):
            continue
        (internal if urllib.parse.urlparse(href).netloc == host else external).append({"href": href, "text": a["text"], "rel": a["rel"], "chrome": a["chrome"]})
    canon = [l.get("href") for l in p.links if "canonical" in l.get("rel", "").lower().split()]
    hreflang = [{"lang": l.get("hreflang"), "href": l.get("href")} for l in p.links if l.get("hreflang")]
    return {
        "title": p.title,
        "title_count": html.lower().count("<title"),
        "description": meta_value(p.meta, "description"),
        "robots": meta_value(p.meta, "robots"),
        "canonical": canon,
        "hreflang": hreflang,
        "og": {k: meta_value(p.meta, k) for k in ("og:title", "og:description", "og:image", "og:type", "og:url")},
        "twitter_card": meta_value(p.meta, "twitter:card"),
        "modified": (meta_value(p.meta, "article:modified_time") or meta_value(p.meta, "og:updated_time") or [None])[0],
        "published": (meta_value(p.meta, "article:published_time") or [None])[0],
        "generator": meta_value(p.meta, "generator"),
        "lang": p.html_lang,
        "body_class": p.body_class,
        "headings": p.headings,
        "h1": [h["text"] for h in p.headings if h["level"] == 1],
        "images": p.images,
        "images_missing_alt": sum(1 for i in p.images if i["alt"] is None),
        "links": {"internal": internal, "external": external},
        "jsonld": [{k: v for k, v in b.items() if k != "data"} for b in p.jsonld],
        "jsonld_data": [b["data"] for b in p.jsonld],
        "microdata": sorted(set(p.microdata)),
        "seo_comments": [c for c in p.comments if re.search(r"seo|rank math|yoast|framework|surerank", c, re.I)],
        "text_blocks": p.blocks,
        "word_count": sum(len(b["text"].split()) for b in p.blocks),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--ua", default="default", help="UA key (%s) or a literal UA string" % ", ".join(USER_AGENTS))
    ap.add_argument("--json", action="store_true", help="print the full analysis as JSON")
    ap.add_argument("--text", action="store_true", help="print readable text blocks only")
    args = ap.parse_args()

    r = fetch(args.url, ua=args.ua)
    if r["error"]:
        print(json.dumps({"url": args.url, "error": r["error"]}))
        sys.exit(2)
    a = analyze(r["body"], r["url"]) if "html" in r["headers"].get("content-type", "") else {}
    if args.text:
        for b in a.get("text_blocks", []):
            print(f"[{b['type']}] {b['text']}")
        return
    result = {
        "url": args.url,
        "final_url": r["url"],
        "status": r["status"],
        "redirects": r["redirects"],
        "x_robots_tag": r["headers"].get("x-robots-tag"),
        "content_type": r["headers"].get("content-type"),
    }
    if args.json:
        a.pop("jsonld_data", None)
        result.update(a)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    result.update({k: a.get(k) for k in ("title", "title_count", "description", "robots", "canonical", "h1", "generator", "microdata", "seo_comments", "word_count", "images_missing_alt")})
    result["jsonld"] = [(b["emitter"], b["types"]) for b in a.get("jsonld", [])]
    result["links"] = {k: len(v) for k, v in a.get("links", {}).items()}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
