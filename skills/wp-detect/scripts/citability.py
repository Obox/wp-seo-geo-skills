#!/usr/bin/env python3
"""Passage citability for WordPress pages: how easily an answer engine can lift a self-contained, factual passage.
Read-only. Heuristic (Estimated), not a measurement of actual citations.

  python3 citability.py https://example.com/post/                      # rendered page, sections split at H2-H4
  python3 citability.py URL URL ...                                    # several pages plus a site summary
  python3 citability.py https://example.com/post/ --wp "wp --path=..." # map passages to the editable builder slot
  python3 citability.py --text draft.md                                # score a draft (# headings, blank-line paragraphs)

Five weighted dimensions per passage (30/25/20/15/10): answer-first quality, self-containment (length near
134-167 words, few dangling pronouns, named entities), structure, specific data (numbers, dates, named sources),
and originality signals. Product pages are scored per zone: short description, description, specifications,
FAQ, and comparison passages separately. Theme chrome (header, footer, nav, sidebars, related products, reviews)
is skipped.
"""
import argparse
import datetime
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import wsg
from fetch import fetch

YEAR = datetime.date.today().year
WEIGHTS = {"answer": 30, "self_contained": 25, "structure": 20, "data": 15, "original": 10}
SKIP = {"script", "style", "noscript", "template", "svg", "nav", "header", "footer", "aside", "form", "button", "select", "head"}
BLOCKS = {"p", "li", "td", "th", "dd", "dt", "blockquote", "figcaption", "summary", "pre"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

# Class or id fragments -> zone. "skip" zones are not content.
ZONES = [
    (r"woocommerce-product-details__short-description|wp-block-post-excerpt", "short_description"),
    (r"\btab-description\b|woocommerce-Tabs-panel--description", "description"),
    (r"woocommerce-product-attributes|\btab-additional_information\b|woocommerce-Tabs-panel--additional_information", "specs"),
    (r"\breviews\b|\btab-reviews\b|woocommerce-Reviews|\bcomments\b|comments-area|comment-list|comment-respond", "skip"),
    (r"\brelated\b|related-posts|ast-related-posts|\bupsells\b|cross-sells|woocommerce-breadcrumb|elementor-location-header|elementor-location-footer|site-header|site-footer|"
     r"widget-area|\bsidebar\b|screen-reader-text|sharedaddy|jp-relatedposts|wp-block-navigation|wp-block-template-part", "skip"),
]
# Fragments match whole class or id tokens (hyphen-aware), so "ast-no-sidebar" on <body> is not a sidebar.
ZONE_RX = [(re.compile(r"(?<![\w-])(?:" + rx.replace("\\b", "") + r")(?![\w-])", re.I), z) for rx, z in ZONES]

PRONOUN = re.compile(r"\b(?:it|its|they|them|their|this|that|these|those|he|she|his|her)\b", re.I)
PROPER = re.compile(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b")


class ContentParser(HTMLParser):
    """Ordered (kind, text, zone) items from the main content of a rendered page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self.title, self.body_class = [], None, ""
        self._stack, self._skip, self._buf, self._head = [], 0, [], None
        self._row, self._in_title = None, False

    def zone(self):
        for _, z in reversed(self._stack):
            if z:
                return z
        return "content"

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        if tag == "body":
            self.body_class = a.get("class", "")
        if tag in VOID:
            if tag == "br":
                self._buf.append(" ")
            return
        z = None
        hay = "" if tag in ("html", "body") else a.get("class", "") + " " + a.get("id", "")
        for rx, name in ZONE_RX:
            if hay.strip() and rx.search(hay):
                z = name
                break
        self._stack.append((tag, z))
        if tag in SKIP or z == "skip":
            self._skip += 1
        if self._skip:
            return
        if tag in BLOCKS or re.fullmatch(r"h[1-6]", tag) or tag == "tr":
            self._flush()
        if re.fullmatch(r"h[1-6]", tag):
            self._head = (tag, [])
        if tag == "tr":
            self._row = []

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if not any(t == tag for t, _ in self._stack):
            return
        if not self._skip:
            if self._head and tag == self._head[0]:
                text = " ".join("".join(self._head[1]).split())
                if text:
                    self.items.append((tag, text, self.zone()))
                self._head, self._buf = None, []
            elif tag in ("td", "th") and self._row is not None:
                self._row.append(" ".join("".join(self._buf).split()))
                self._buf = []
            elif tag == "tr" and self._row is not None:
                cells = [c for c in self._row if c]
                if cells:
                    self.items.append(("row", ": ".join(cells) if len(cells) == 2 else " | ".join(cells), self.zone()))
                self._row = None
            elif tag in BLOCKS:
                self._flush(tag)
        while self._stack:
            t, z = self._stack.pop()
            if t in SKIP or z == "skip":
                self._skip -= 1
            if t == tag:
                break

    def handle_data(self, data):
        if self._in_title and self.title is None:
            self.title = data.strip()
        if self._skip:
            return
        if self._head:
            self._head[1].append(data)
        else:
            self._buf.append(data)

    def _flush(self, tag="p"):
        if self._row is not None:
            self._buf.append(" ")
            return
        text = " ".join("".join(self._buf).split())
        self._buf = []
        if len(text.split()) >= 3:
            self.items.append(("li" if tag == "li" else "p", text, self.zone()))


ZONE_LABEL = {"short_description": "Short description", "specs": "Specifications"}


def sections(items):
    """Group items into passages at H2-H4 and wherever the zone changes. Returns (sections, H1 text)."""
    out, title, last_heading = [], None, "Introduction"
    cur = None
    for kind, text, zone in items:
        if kind == "h1":
            title = title or text
            continue
        if kind in ("h2", "h3", "h4"):
            if cur and cur["parts"]:
                out.append(cur)
            last_heading = text
            cur = {"heading": text, "zone": zone, "parts": [], "lists": 0, "rows": 0}
            continue
        if cur is None or (cur["parts"] and zone != cur["zone"]):
            if cur and cur["parts"]:
                out.append(cur)
            cur = {"heading": ZONE_LABEL.get(zone, last_heading), "zone": zone, "parts": [], "lists": 0, "rows": 0}
        elif not cur["parts"]:
            cur["zone"] = zone
        cur["parts"].append(text)
        cur["lists"] += kind == "li"
        cur["rows"] += kind == "row"
    if cur and cur["parts"]:
        out.append(cur)
    return out, title


def kind_of(sec, product):
    z, h = sec["zone"], (sec["heading"] or "")
    if z in ("short_description", "specs"):
        return z
    if h.strip().endswith("?"):
        return "faq"
    if re.search(r"\b(vs\.?|versus|compare[ds]?|comparison|difference|alternatives?)\b", h, re.I) or (sec["rows"] >= 3 and z != "specs"):
        return "comparison"
    return "description" if product and z == "description" else "passage"


def score_passage(text, heading=None, lists=0, rows=0):
    words = text.split()
    n = len(words)
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    s = dict.fromkeys(WEIGHTS, 0)

    # Answer-first (30)
    first = " ".join(words[:60])
    if re.search(r"\b\w+\s+(?:is|are)\s+(?:a|an|the)\s|\b\w+\s+refers?\s+to\s|\b\w+\s+means?\s|\bdefined\s+as\b", text, re.I):
        s["answer"] += 12
    if re.search(r"\b(?:is|are|was|were|means?|refers?|costs?|takes?|lasts?)\b|\d+(?:\.\d+)?\s*%|[$€£]\s?\d|\b\d+\s+(?:minutes|hours|days|weeks|months|years|mm|cm|m|kg|g|lb)\b", first, re.I):
        s["answer"] += 8
    if heading and heading.strip().endswith("?"):
        s["answer"] += 5
    if sentences:
        s["answer"] += round(5 * sum(1 for x in sentences if 5 <= len(x.split()) <= 25) / len(sentences))
    if re.search(r"^(?:but|however|and|so|also|this|that|it|they)\b", text.strip(), re.I):
        s["answer"] -= 4

    # Self-containment (25)
    if 134 <= n <= 167:
        s["self_contained"] += 10
    elif 100 <= n <= 200:
        s["self_contained"] += 7
    elif 50 <= n <= 250:
        s["self_contained"] += 4
    elif 30 <= n <= 400:
        s["self_contained"] += 2
    ratio = len(PRONOUN.findall(text)) / n if n else 1
    s["self_contained"] += 8 if ratio < 0.02 else 5 if ratio < 0.04 else 3 if ratio < 0.06 else 0
    proper = len(PROPER.findall(text))
    s["self_contained"] += 7 if proper >= 3 else 4 if proper >= 1 else 0

    # Structure (20)
    if sentences:
        avg = n / len(sentences)
        s["structure"] += 8 if 10 <= avg <= 20 else 5 if 8 <= avg <= 25 else 2
    if lists >= 2 or rows >= 2:
        s["structure"] += 6
    if re.search(r"\b(?:first|second|third|finally|step\s+\d+|\d+\.\s)", text, re.I):
        s["structure"] += 3
    if heading and heading not in ("Introduction",):
        s["structure"] += 3

    # Specific data (15)
    s["data"] += min(3 * len(re.findall(r"\d+(?:\.\d+)?\s*%", text)), 6)
    s["data"] += min(2 * len(re.findall(r"[$€£]\s?\d[\d,.]*", text)), 4)
    s["data"] += min(len(re.findall(r"\b\d+(?:[.,]\d+)?\s*(?:mm|cm|m|km|kg|g|lb|oz|ml|l|w|v|mah|gb|tb|hz|minutes?|hours?|days?|weeks?|months?|years?|times|x)\b", text, re.I)), 4)
    if re.search(rf"\b(?:19\d\d|20[0-{str(YEAR)[2]}]\d)\b", text):
        s["data"] += 1
    if re.search(r"\b(?:according to|reported by|published by|data from|source:)\s+(?:the\s+)?[A-Z]", text) or re.search(r"\([A-Z][A-Za-z&. ]+,?\s+(?:19|20)\d\d\)", text):
        s["data"] += 2

    # Originality (10)
    if re.search(r"\b(?:our (?:research|study|data|analysis|survey|tests?|testing|findings|measurements)|in our (?:workshop|lab|store|kitchen|clinic|office)"
                 r"|we (?:found|tested|measured|surveyed|analy[sz]ed|compared|timed))\b|\bacross \d+ (?:attempts|units|samples|sites|customers|tests)\b", text, re.I):
        s["original"] += 5
    if re.search(r"\b(?:for example|for instance|case study|in practice|in our experience|hands-on)\b", text, re.I):
        s["original"] += 3
    if re.search(r"\b(?:using|with|via|through)\s+[A-Z][a-z]+", text):
        s["original"] += 2

    s = {k: max(0, min(v, WEIGHTS[k])) for k, v in s.items()}
    total = sum(s.values())
    weakest = min(WEIGHTS, key=lambda k: s[k] / WEIGHTS[k])
    return {"words": n, "score": total, "grade": "A" if total >= 80 else "B" if total >= 65 else "C" if total >= 50 else "D" if total >= 35 else "F",
            "breakdown": s, "weakest": weakest}


ADVICE = {
    "answer": "Open with a one or two sentence direct answer that names the subject (\"X is ...\", \"X takes ...\").",
    "self_contained": "Name the subject instead of it/this/they, keep the passage near 130-170 words, and include the specific names involved.",
    "structure": "Split into short sentences; use a list or table for steps, options, or specifications; give the section a descriptive (or question) heading.",
    "data": "Add the specific numbers, dates, measurements, or named sources the page can stand behind. Never invent them.",
    "original": "Add first-hand detail: what was tested or observed, an example, or the product or tool used.",
}


def norm_text(t):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", (t or "").lower())).strip()


def analyze_url(url, wp=None, post_id=None):
    r = fetch(url)
    if r["error"] or r["status"] != 200 or "html" not in r["headers"].get("content-type", ""):
        return {"url": url, "status": r["status"], "error": r["error"] or "not an HTML page"}
    p = ContentParser()
    p.feed(r["body"])
    product = "single-product" in p.body_class
    secs, title = sections(p.items)
    slots, owner = None, None
    if wp:
        pid = post_id or re.search(r"\b(?:postid|page-id)-(\d+)\b", p.body_class)
        pid = pid if isinstance(pid, int) else (int(pid.group(1)) if pid else None)
        if pid:
            try:
                ex = wsg.run_php(wp, "builder_content.php", "extract", pid)
                slots = [(t["path"], norm_text(t["text"])) for t in ex.get("text", [])]
                owner = {"post": pid, "format": ex.get("format"), "writable": ex.get("writable")}
            except (RuntimeError, ValueError) as e:
                owner = {"post": pid, "error": str(e)[:200]}
    return {"url": url, "status": 200, "title": title or p.title, "page_type": "product" if product else ("post" if "single-post" in p.body_class else "page"),
            "content_owner": owner, "blocks": score_sections(secs, product, slots)}


def score_sections(secs, product, slots=None):
    blocks = []
    for sec in secs:
        text = " ".join(sec["parts"])
        kind = kind_of(sec, product)
        if len(text.split()) < 20 and kind not in ("short_description", "specs"):
            continue
        sc = score_passage(text, sec["heading"], sec["lists"], sec["rows"])
        b = {"heading": sec["heading"], "kind": kind, **sc, "advice": ADVICE[sc["weakest"]], "preview": " ".join(text.split()[:30]) + ("..." if sc["words"] > 30 else "")}
        if slots is not None:
            fixed = {"short_description": "woo_catalog.php set short", "specs": "WooCommerce attributes (read-only for this pack)"}
            probe = norm_text(" ".join(text.split()[:10]))
            hit = next((path for path, t in slots if probe and probe in t), None)
            b["edit_path"] = fixed.get(kind) or hit or "not in stored content (theme, template, widget, or plugin)"
        blocks.append(b)
    return blocks


def from_text(path):
    items, para = [], []
    def push():
        if para:
            items.append(("p", " ".join(para), "content"))
            para.clear()
    for line in Path(path).read_text().splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            push()
            items.append((f"h{len(m.group(1))}", m.group(2).strip(), "content"))
        elif re.match(r"^\s*([-*]|\d+\.)\s+", line):
            push()
            items.append(("li", re.sub(r"^\s*([-*]|\d+\.)\s+", "", line), "content"))
        elif not line.strip():
            push()
        else:
            para.append(line.strip())
    push()
    secs, title = sections(items)
    return {"url": None, "source": str(path), "title": title, "page_type": "draft", "blocks": score_sections(secs, False)}


def summarize(page):
    bl = page.get("blocks") or []
    if not bl:
        return {"blocks": 0}
    by_kind = {}
    for b in bl:
        by_kind.setdefault(b["kind"], []).append(b["score"])
    return {"blocks": len(bl), "average": round(sum(b["score"] for b in bl) / len(bl), 1),
            "coverage_65": round(100 * sum(b["score"] >= 65 for b in bl) / len(bl)),
            "optimal_length": sum(134 <= b["words"] <= 167 for b in bl),
            "grades": {g: sum(b["grade"] == g for b in bl) for g in "ABCDF"},
            "by_kind": {k: round(sum(v) / len(v), 1) for k, v in by_kind.items()}}


def page_findings(page, s):
    F = []
    u = page.get("url") or page.get("source")
    if not s.get("blocks"):
        F.append(wsg.finding("medium", "No scoreable passages (fewer than 20 words per section, or content rendered by JavaScript)", u, owner="content", code="no-passages"))
        return F
    if s["average"] < 35:
        F.append(wsg.finding("medium", "Low passage citability across the page", u, {"average": s["average"]}, "content", code="citability-low"))
    weak = [b for b in page["blocks"] if b["score"] < 35 and b["kind"] not in ("specs",)]
    if weak:
        F.append(wsg.finding("review", "Weak passages to rewrite first", u, [{"heading": b["heading"], "score": b["score"], "weakest": b["weakest"]} for b in sorted(weak, key=lambda b: b["score"])[:5]], "content", code="passage-weak"))
    if page.get("page_type") == "product":
        kinds = {b["kind"] for b in page["blocks"]}
        if "specs" not in kinds:
            F.append(wsg.finding("low", "Product has no specifications table (Additional information) for engines to quote", u, owner="WooCommerce attributes (user)", code="product-no-specs"))
        if "faq" not in kinds:
            F.append(wsg.finding("info", "Product has no question-style section (FAQ)", u, owner="content", code="product-no-faq"))
        short = next((b for b in page["blocks"] if b["kind"] == "short_description"), None)
        if short and short["words"] < 15:
            F.append(wsg.finding("low", "Short description too thin to stand alone as an answer", u, {"words": short["words"]}, "content", code="short-description-thin"))
    return F


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--wp")
    ap.add_argument("--text")
    ap.add_argument("--all", action="store_true", help="print every block (default: weakest 5 and strongest 3 per page)")
    args = ap.parse_args()
    if not args.urls and not args.text:
        ap.error("give one or more URLs or --text FILE")
    pages = [from_text(args.text)] if args.text else [analyze_url(u, args.wp) for u in args.urls]
    F, out = [], []
    for pg in pages:
        if pg.get("error"):
            F.append(wsg.finding("medium", "Page could not be scored", pg["url"], pg["error"], code="fetch-failed"))
            out.append(pg)
            continue
        s = summarize(pg)
        F += page_findings(pg, s)
        bl = pg["blocks"]
        row = {k: v for k, v in pg.items() if k != "blocks"}
        row["summary"] = s
        if args.all:
            row["blocks"] = bl
        else:
            row["weakest"] = sorted(bl, key=lambda b: b["score"])[:5]
            row["strongest"] = sorted(bl, key=lambda b: -b["score"])[:3]
        out.append(row)
    scored = [p for p in out if p.get("summary", {}).get("blocks")]
    site = {"pages": len(out), "scored": len(scored),
            "average": round(sum(p["summary"]["average"] for p in scored) / len(scored), 1) if scored else None}
    print(json.dumps({"label": "Estimated (heuristic passage score, not observed citations)", "site": site, "pages": out,
                      "findings": wsg.sort_findings(F)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
