#!/usr/bin/env python3
"""SEO drift: take a baseline, then check what changed. Read-only.

  python3 drift.py baseline https://example.com [--wp "wp --path=..."] [--limit 200]
  python3 drift.py check .wp-seo-geo/baseline-example.com-20261015-1200.json [--wp ...]   # recrawl the same URLs, compare
  python3 drift.py compare OLD.json NEW.json                                             # compare two snapshots

A baseline is a crawl.py snapshot: robots.txt, sitemap URL set, and per-page status, title, description, canonical,
robots, H1, JSON-LD types, word count, sitemap membership, and (with --wp) stored SEO meta and core settings.
"""
import argparse
import difflib
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import wsg

HERE = Path(__file__).resolve().parent


def noindex(p):
    return "noindex" in (",".join(p.get("robots") or []) + "," + (p.get("x_robots") or "")).lower()


def first(v):
    return (v or [None])[0] if isinstance(v, list) else v


def compare(old, new):
    F = []
    # site level
    o_rt, n_rt = old.get("robots_txt") or {}, new.get("robots_txt") or {}
    if o_rt.get("sha1") != n_rt.get("sha1"):
        diff = list(difflib.unified_diff((o_rt.get("body") or "").splitlines(), (n_rt.get("body") or "").splitlines(), "before", "after", lineterm="", n=0))
        added = [l[1:] for l in diff if l.startswith("+") and not l.startswith("+++")]
        sev = "critical" if any(l.strip().lower() == "disallow: /" for l in added) else "high" if any(l.lower().startswith("disallow") for l in added) else "medium"
        F.append(wsg.finding(sev, "robots.txt changed", new["base"] + "/robots.txt", diff[:40], "seo-suite", code="robots-changed"))
    if (old.get("sitemap") or {}).get("index") != (new.get("sitemap") or {}).get("index") or (old.get("sitemap") or {}).get("source") != (new.get("sitemap") or {}).get("source"):
        F.append(wsg.finding("high", "Sitemap location or generator changed", evidence={"before": {k: old["sitemap"].get(k) for k in ("index", "source")}, "after": {k: new["sitemap"].get(k) for k in ("index", "source")}}, owner="seo-suite", code="sitemap-source-changed"))
    o_urls, n_urls = {wsg.norm(u) for u in old.get("sitemap_urls") or []}, {wsg.norm(u) for u in new.get("sitemap_urls") or []}
    removed = sorted(o_urls - n_urls)
    if removed:
        F.append(wsg.finding("high", "URLs removed from the sitemap", removed[:50], f"{len(removed)} URL(s)", "seo-suite", code="sitemap-removed"))
    added = sorted(n_urls - o_urls)
    if added:
        F.append(wsg.finding("info", "URLs added to the sitemap", added[:50], f"{len(added)} URL(s)", code="sitemap-added"))
    os_, ns_ = old.get("settings") or {}, new.get("settings") or {}
    for k in ("blog_public", "permalink_structure", "show_on_front", "page_on_front", "attachment_pages", "physical_robots_txt", "physical_llms_txt"):
        if k in os_ and k in ns_ and os_[k] != ns_[k]:
            sev = "critical" if k == "blog_public" and ns_[k] == 0 else "high" if k in ("permalink_structure", "blog_public") else "medium"
            F.append(wsg.finding(sev, f"WordPress setting changed: {k}", evidence={"before": os_[k], "after": ns_[k]}, owner="WordPress settings", code="setting-changed"))

    # page level
    op = {wsg.norm(p["url"]): p for p in old["pages"]}
    np_ = {wsg.norm(p["url"]): p for p in new["pages"]}
    for u, a in op.items():
        b = np_.get(u)
        url = a["url"]
        if not b:
            continue
        def add(sev, title, before, after, owner="seo-suite", code=None):
            F.append(wsg.finding(sev, title, url, {"before": before, "after": after}, owner, code=code))
        if a.get("status") != b.get("status"):
            sev = "critical" if (b.get("status") or 0) >= 400 and (a.get("status") or 0) < 400 else "medium"
            add(sev, "Status changed", a.get("status"), b.get("status"), "server", "status")
            if (b.get("status") or 0) >= 400:
                continue
        if wsg.norm(a.get("final_url")) != wsg.norm(b.get("final_url")):
            add("high", "Now redirects elsewhere", a.get("final_url"), b.get("final_url"), "server", "redirect")
            continue
        if noindex(a) != noindex(b):
            add("critical" if noindex(b) else "high", "noindex added" if noindex(b) else "noindex removed", a.get("robots") or a.get("x_robots"), b.get("robots") or b.get("x_robots"), code="robots")
        if wsg.norm(first(a.get("canonical"))) != wsg.norm(first(b.get("canonical"))) and not (noindex(b) and not first(b.get("canonical"))):
            add("high", "Canonical changed", first(a.get("canonical")), first(b.get("canonical")), code="canonical")
        if (a.get("title") or "") != (b.get("title") or ""):
            add("medium", "Title changed", a.get("title"), b.get("title"), code="title")
        if first(a.get("description")) != first(b.get("description")):
            add("low" if b.get("description") else "medium", "Meta description changed" if b.get("description") else "Meta description removed", first(a.get("description")), first(b.get("description")), code="description")
        if (a.get("h1") or []) != (b.get("h1") or []):
            add("medium", "H1 changed", a.get("h1"), b.get("h1"), "content", "h1")
        ta = sorted({t for j in a.get("jsonld") or [] for t in j["types"]})
        tb = sorted({t for j in b.get("jsonld") or [] for t in j["types"]})
        if ta != tb:
            lost = sorted(set(ta) - set(tb))
            add("high" if {"Product", "Organization", "Article", "BreadcrumbList"} & set(lost) else "low", "Structured data types changed", ta, tb, code="schema")
        wa, wb = a.get("word_count") or 0, b.get("word_count") or 0
        if wa and abs(wb - wa) / wa > 0.3:
            add("medium" if wb < wa else "info", "Content length changed by more than 30%", wa, wb, "content", "words")
        if a.get("in_sitemap") and not b.get("in_sitemap"):
            add("high", "Dropped out of the sitemap", True, False, code="sitemap")
        sa, sb = a.get("stored") or {}, b.get("stored") or {}
        for k in sorted(set(sa) & set(sb)):
            if sa[k] != sb[k] and not (k in ("title", "description") and (a.get("title"), first(a.get("description"))) != (b.get("title"), first(b.get("description")))):
                add("low", f"Stored SEO field changed: {k}", sa[k], sb[k], code="stored")
    missing = [op[u]["url"] for u in op if u not in np_]
    return wsg.sort_findings(F), missing


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("baseline")
    b.add_argument("url")
    b.add_argument("--wp")
    b.add_argument("--limit", type=int, default=200)
    b.add_argument("--workers", type=int, default=3)
    c = sub.add_parser("check")
    c.add_argument("baseline")
    c.add_argument("--wp")
    c.add_argument("--workers", type=int, default=3)
    m = sub.add_parser("compare")
    m.add_argument("old")
    m.add_argument("new")
    args = ap.parse_args()

    if args.cmd == "baseline":
        wsg.OUT_DIR.mkdir(parents=True, exist_ok=True)
        import time
        out = wsg.OUT_DIR / f"baseline-{wsg.host_slug(wsg.base_of(args.url))}-{time.strftime('%Y%m%d-%H%M')}.json"
        cmd = [sys.executable, str(HERE / "crawl.py"), args.url, "--limit", str(args.limit), "--workers", str(args.workers), "--out", str(out)] + (["--wp", args.wp] if args.wp else [])
        p = subprocess.run(cmd, capture_output=True, text=True)
        sys.stderr.write(p.stderr[-500:])
        print(json.dumps({"baseline": str(out), "crawl": json.loads(p.stdout) if p.stdout.strip().startswith("{") else p.stdout[-500:]}, indent=2))
        return

    if args.cmd == "check":
        old = wsg.load_json(args.baseline)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            fh.write("\n".join(p["url"] for p in old["pages"]))
            urls_file = fh.name
        new_path = wsg.OUT_DIR / ("check-" + Path(args.baseline).name.replace("baseline-", "").replace("crawl-", ""))
        wp = args.wp or None
        if old.get("access") == "wp-cli" and not wp:
            sys.stderr.write("note: baseline has stored meta and settings; pass --wp to compare them too\n")
        cmd = [sys.executable, str(HERE / "crawl.py"), old["base"], "--urls", urls_file, "--workers", str(args.workers), "--limit", str(len(old["pages"]) + 1), "--out", str(new_path)] + (["--wp", wp] if wp else [])
        p = subprocess.run(cmd, capture_output=True, text=True)
        os.unlink(urls_file)
        if p.returncode:
            print(json.dumps({"error": p.stderr[-800:]}))
            sys.exit(1)
        new = wsg.load_json(new_path)
    else:
        old, new = wsg.load_json(args.old), wsg.load_json(args.new)
        new_path = args.new

    F, missing = compare(old, new)
    print(json.dumps({"baseline_taken": old.get("taken"), "checked": new.get("taken"), "current_snapshot": str(new_path),
                      "summary": dict(Counter(f["severity"] for f in F)), "findings": F,
                      "not_compared": missing[:50]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
