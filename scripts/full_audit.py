#!/usr/bin/env python3
"""One SEO + GEO audit report for a WordPress site. Read-only.

Runs the pack's checks, classifies every finding, and writes a markdown report plus a JSON queue
that Claude or Cursor can keep executing. Modes (see references/shared/full-audit.md):

  blitz    apply mechanical fixes after one backup confirmation; draft copy and wait
  guided   draft mechanical fixes and copy; one approved batch at a time
  review   default; mechanical fixes listed for approval; copy waits until picked
  strict   evidence and a question per item; no drafts and no change files

  python3 full_audit.py https://example.com
  python3 full_audit.py https://example.com --wp "wp --path=/srv/site" --mode blitz
  python3 full_audit.py https://example.com --mode guided --gsc pages.csv --keywords words.csv
  python3 full_audit.py --self-test

Nothing here writes to WordPress. Queue items with apply "safe_write" are input for a later
safe_write.py dry run, after the user has named a backup or a staging copy.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

import fingerprint as fingerprint_mod
import wsg

HERE = Path(__file__).resolve().parent
MODES = ("blitz", "guided", "review", "strict")
ALIASES = {"wild": "blitz", "auto": "blitz", "aggressive": "blitz", "manual": "strict", "gate": "strict"}
DEPTH = {
    "blitz": {"limit": 300, "workers": 2, "delay": 0.3, "geo_sample": 12, "schema": 4, "shop_sample": 6},
    "guided": {"limit": 200, "workers": 2, "delay": 0.3, "geo_sample": 8, "schema": 3, "shop_sample": 5},
    "review": {"limit": 150, "workers": 2, "delay": 0.2, "geo_sample": 8, "schema": 2, "shop_sample": 5},
    "strict": {"limit": 80, "workers": 2, "delay": 0.2, "geo_sample": 5, "schema": 1, "shop_sample": 3},
}
GATES = {
    "blitz": {"mechanical": "auto", "judgment": "confirm", "decision": "human", "handoff": "handoff"},
    "guided": {"mechanical": "confirm", "judgment": "confirm", "decision": "human", "handoff": "handoff"},
    "review": {"mechanical": "confirm", "judgment": "human", "decision": "human", "handoff": "handoff"},
    "strict": {"mechanical": "human", "judgment": "human", "decision": "human", "handoff": "handoff"},
}
SEVERITY_ORDER = wsg.SEVERITY_ORDER
GATE_ORDER = {"human": 0, "confirm": 1, "auto": 2, "handoff": 3, "note": 4}
WRITE_AREA = {
    "wp-meta-optimizer": "seo",
    "wp-schema": "schema",
    "wp-sitemap-robots": "robots",
    "wp-ai-crawlers": "robots",
    "wp-internal-links": "content",
    "wp-content-refresh": "content",
    "wp-geo-citability": "content",
    "wp-ecommerce-seo": "seo",
    "wp-seo-page": "seo",
}
MECHANICAL = {
    "canonical-broken", "canonical-missing", "link-redirect", "link-suggestion",
    "robots-no-sitemap", "search-indexable", "attachment-pages", "llms-link-redirect",
}
DECISION = {
    "money-noindex", "blog-public-off", "home-noindex", "engine-blocked", "robots-block-all",
    "robots-physical", "physical-robots-txt", "schema-duplicate", "multiple-seo-suites",
    "unknown-seo-suite", "seo-suite-not-configured", "theme-schema-duplicate", "theme-seo-output",
    "builder-seo-output", "multiple-product-schema", "no-product-schema", "search-engines-discouraged",
    "woocommerce-coming-soon", "multiple-redirect-owners", "ai-crawlers-blocked", "ai-user-blocked",
    "ai-training-blocked", "ai-path-blocked", "ua-blocked", "author-archive", "date-archive",
    "author-enumeration", "geo-no-about", "geo-no-author", "geo-no-entity", "geo-no-sameas",
        "product-no-specs", "product-no-faq", "image-alt", "thin-pages", "canonical-elsewhere",
        "duplicate-entity", "duplicate-entity-same", "microdata",
    "canonical-multiple", "title-multiple", "description-multiple", "sitemap-noindex",
    "sitemap-noncanonical", "sitemap-missing", "sitemap-child-error", "sitemap-unlisted-child",
    "hreflang-xdefault", "hreflang-reciprocal", "nosnippet", "noai-directive", "llms-missing",
    "llms-physical", "llms-link-broken", "llms-link-noindex", "leftover-meta", "value-differs",
    "not-migrated", "noindex-not-carried", "nofollow-not-carried", "untranslated-variable",
    "content-signal-unknown", "page-error", "link-broken", "link-orphan", "shop-indexation",
}
HANDOFF = {
    "security-headers", "no-https-redirect", "https-redirect-target", "https-redirect-temporary",
    "host-duplicate", "trailing-slash", "cloudflare-managed-robots", "robots-missing",
    "llms-error", "llms-redirect", "llms-content-type",
}
NOTE_CODES = {"yoast-indexables-off"}
JUDGMENT = {
    "title-missing", "title-long", "title-short", "title-duplicate",
    "description-missing", "description-long", "description-short", "description-duplicate",
    "ctr-low", "h1-missing", "h1-multiple", "citability-low", "passage-weak", "no-passages",
    "short-description-thin", "geo-thin-html", "jsonld-invalid", "invalid-json", "llms-no-h1", "llms-no-summary",
    "llms-no-links", "llms-multiple-h1", "llms-bad-item", "llms-preamble", "llms-empty-section",
    "llms-large", "llms-offsite", "llms-not-in-sitemap", "llms-bom", "llms-other-generator",
}
QUESTIONS = {
    "money-noindex": "Should each listed URL stay out of search?",
    "blog-public-off": "Should this site be visible to search engines? Discourage search engines is on.",
    "home-noindex": "Should the home page be indexed?",
    "engine-blocked": "Should Googlebot or Bingbot be allowed to crawl?",
    "robots-block-all": "robots.txt blocks the whole site. Should crawlers be allowed back in?",
    "schema-duplicate": "Which system should remain the only owner of this schema? Leave both on until you decide.",
    "image-alt": "What does each image show? Alt text has to come from you or from text already on the page.",
    "thin-pages": "Should these thin URLs stay indexed, be expanded, or be noindexed?",
    "canonical-elsewhere": "Is the canonical to another URL deliberate?",
    "canonical-multiple": "Two canonicals are printing. Which system should keep the tag?",
    "ai-crawlers-blocked": "Which AI crawlers should be allowed to fetch pages?",
    "ai-training-blocked": "Training crawlers are blocked. Keep that policy, or open it?",
    "ai-user-blocked": "User-initiated AI fetchers are blocked. Keep that, or allow them?",
    "geo-no-about": "Is there an About page under a different URL, or should one be written?",
    "geo-no-author": "Who should the byline name, and is that person already a user on the site?",
    "geo-no-sameas": "Which official profile URLs should sameAs list?",
    "geo-no-entity": "What is the legal name, the logo URL, and the entity type (Organization or Person)?",
    "product-no-specs": "Which product attributes should the specifications table include?",
    "product-no-faq": "Which real questions should a product FAQ answer? Supply the answers.",
    "llms-missing": "Do you want an llms.txt index? It is optional, and no major engine documents using it for ranking.",
    "shop-indexation": "Should this catalog URL stay in the sitemap?",
    "leftover-meta": "Leftover fields from a previous SEO plugin are still stored. Compare and copy the ones you still want?",
    "title-multiple": "The theme prints a second title. Turn that theme output off?",
    "description-multiple": "The theme prints a second meta description. Turn that theme output off?",
    "sitemap-missing": "No XML sitemap was found. Which system should publish one, the SEO suite or WordPress core?",
    "link-broken": "The target is gone. What should the link point at, or should it be removed?",
    "page-error": "This URL returns an error. Restore the page, redirect it, or remove the links to it?",
}
INSTRUCTIONS = {
    "blitz": (
        "Wide open. The audit wrote nothing. After the user names a backup, a snapshot, or a staging or local copy, "
        "apply every queue item with gate auto and apply safe_write, in batches inside agent.caps, one safe_write.py "
        "dry run then one apply per batch. Stop on the first error. Items with apply dry-run-only are shown and not applied. "
        "Draft confirm items from text already on the site and stop with that next batch. Leave human, handoff, and note items untouched. "
        "Do not turn off a plugin module, WooCommerce structured data, or a theme feature."
    ),
    "guided": (
        "Draft every confirm item. Judgment items are wording taken from the page itself. Mechanical items become a change file. "
        "Show one batch and wait for approval before safe_write.py --apply. Then take the next batch. "
        "Human items stay as questions until the user answers them."
    ),
    "review": (
        "Default. Show the report. Mechanical confirm items can become a dry-run when the user asks to continue. "
        "Judgment and decision items wait until the user picks them by id. Apply nothing in this turn."
    ),
    "strict": (
        "Stop after the report. Every item is a question for a person. Do not draft wording and do not build a change file. "
        "The next action starts only when the user answers one item by id."
    ),
}
DRY_RUN_OWNERS = {"bricks", "divi", "divi4", "divi5", "flatsome"}
SECRET_MARKERS = ("password", "passwd", "secret", "app_password", "token=")


def normalize_mode(mode):
    m = (mode or "review").strip().lower()
    m = ALIASES.get(m, m)
    if m not in MODES:
        raise SystemExit(f"mode must be one of {', '.join(MODES)} (got {mode})")
    return m


def looks_secret(text):
    low = (text or "").lower()
    return any(s in low for s in SECRET_MARKERS)


def class_of(f):
    code = f.get("code") or ""
    if f.get("severity") == "info" or code in NOTE_CODES:
        return "note"
    if code == "shop-indexation":
        text = json.dumps({"t": f.get("title"), "e": f.get("evidence"), "u": f.get("url")}, ensure_ascii=False).lower()
        if any(w in text for w in ("/cart", "/checkout", "my-account", "cart page", "checkout page", "account page")):
            return "mechanical"
        return "decision"
    if code in MECHANICAL:
        return "mechanical"
    if code in DECISION:
        return "decision"
    if code in HANDOFF:
        return "handoff"
    if code in JUDGMENT:
        return "judgment"
    return "judgment"


def skill_for(code):
    if code in {
        "multiple-seo-suites", "unknown-seo-suite", "seo-suite-not-configured", "yoast-indexables-off",
        "search-engines-discouraged", "woocommerce-coming-soon", "multiple-product-schema", "no-product-schema",
        "theme-schema-duplicate", "theme-seo-output", "builder-seo-output", "physical-robots-txt", "multiple-redirect-owners",
    }:
        return "wp-detect"
    if code in {
        "title-missing", "title-long", "title-short", "title-duplicate", "title-multiple",
        "description-missing", "description-long", "description-short", "description-duplicate",
        "description-multiple", "ctr-low",
    }:
        return "wp-meta-optimizer"
    if code in {"jsonld-invalid", "invalid-json", "schema-duplicate", "duplicate-entity", "duplicate-entity-same",
                "microdata", "geo-no-entity", "geo-no-sameas", "geo-no-author"}:
        return "wp-schema"
    if code in {"citability-low", "passage-weak", "no-passages", "short-description-thin", "geo-thin-html", "product-no-faq"}:
        return "wp-geo-citability"
    if code.startswith("llms"):
        return "wp-llmstxt"
    if code.startswith("ai-") or code in {"engine-blocked", "ua-blocked", "cloudflare-managed-robots", "nosnippet", "noai-directive", "content-signal-unknown"}:
        return "wp-ai-crawlers"
    if code.startswith("sitemap") or code.startswith("robots") or code in {
        "blog-public-off", "search-indexable", "attachment-pages", "author-archive", "date-archive", "author-enumeration",
    }:
        return "wp-sitemap-robots"
    if code.startswith("shop") or code in {"product-no-specs"}:
        return "wp-ecommerce-seo"
    if code.startswith("link"):
        return "wp-internal-links"
    if code in {"leftover-meta", "value-differs", "not-migrated", "noindex-not-carried", "nofollow-not-carried", "untranslated-variable"}:
        return "wp-migration-check"
    if code in HANDOFF or code == "generator":
        return "server"
    if code in {"geo-no-about"}:
        return "wp-content-refresh"
    return "wp-seo-page"


def question_for(cls, code):
    if cls == "note":
        return None
    if cls == "handoff":
        return "This sits with the host, the firewall, or the server. The pack does not change it."
    if cls == "decision":
        return QUESTIONS.get(code, "Decide this before anything is drafted.")
    if cls == "judgment":
        return "Draft the wording from text already on the site, then approve it or edit it."
    return "The measured value determines the fix. Approve the batch to apply it."


def urls_of(f):
    out = []
    u = f.get("url")
    if isinstance(u, list):
        out.extend(x for x in u if isinstance(x, str))
    elif isinstance(u, str):
        out.append(u)
    extra = f.get("urls") if isinstance(f.get("urls"), list) else []
    out.extend(x for x in extra if isinstance(x, str))
    ev = f.get("evidence")
    if isinstance(ev, list) and ev and all(isinstance(x, str) and x.startswith("http") for x in ev[:5]):
        out.extend(x for x in ev if isinstance(x, str))
    seen, res = set(), []
    for x in out:
        key = wsg.norm(x) if "://" in x else x
        if key not in seen:
            seen.add(key)
            res.append(x)
    return res


def brief(value, limit=600):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        text = json.dumps(value, ensure_ascii=False)
        if len(text) <= limit:
            return value
        return text[:limit] + "…"
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "…"


def assign(f, mode, access, writes, source_owner=None):
    """One queue item. Used by the report and by --self-test."""
    cls = class_of(f)
    code = f.get("code") or ""
    if cls == "note":
        gate = "note"
    else:
        gate = GATES[mode][cls]
    skill = f.get("skill") or skill_for(code)
    area = WRITE_AREA.get(skill)
    blocked = bool(area and (writes or {}).get(area) is False)
    if gate == "auto" and blocked:
        gate = "human"
    if gate == "auto" and access != "wp-cli":
        gate = "confirm"
    dry = (source_owner or "").lower() in DRY_RUN_OWNERS
    if gate in ("handoff", "note", "human") or access != "wp-cli":
        apply = "none"
    elif dry:
        apply = "dry-run-only"
    else:
        apply = "safe_write"
    question = question_for(cls, code)
    if blocked and gate == "human":
        question = "Writes in this area are blocked by a stack conflict. Resolve that conflict first. " + (question or "")
    urls = urls_of(f)
    return {
        "gate": gate,
        "class": cls,
        "severity": f.get("severity") or "medium",
        "code": code or None,
        "title": f.get("title") or code or "Finding",
        "urls": urls[:25],
        "url_count": len(urls),
        "evidence": brief(f.get("evidence")),
        "owner": f.get("owner"),
        "fix": f.get("fix"),
        "skill": skill,
        "question": question,
        "draft": gate == "confirm" and cls == "judgment",
        "apply": apply,
    }


def run_json(script, args, timeout=900):
    p = subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True, timeout=timeout, env=os.environ)
    text = (p.stdout or "").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.rfind("\n{")
        try:
            data = json.loads(text[start + 1:] if start >= 0 else text)
        except json.JSONDecodeError:
            tail = (p.stderr or text)[-500:]
            raise RuntimeError(f"{script} failed ({p.returncode}): {tail}")
    if isinstance(data, dict) and data.get("error") and p.returncode != 0:
        raise RuntimeError(f"{script}: {data['error']}")
    if p.returncode != 0 and not isinstance(data, dict):
        raise RuntimeError(f"{script} exited {p.returncode}")
    return data


def sample_urls(snap, n, base):
    home = base.rstrip("/") + "/"
    found = []
    for p in snap.get("pages") or []:
        if p.get("status") != 200:
            continue
        u = p.get("final_url") or p.get("url")
        if isinstance(u, str):
            found.append(u)
    ordered = [home] + [u for u in found if wsg.norm(u) != wsg.norm(home)]
    out, seen = [], set()
    for u in ordered:
        k = wsg.norm(u)
        if k in seen:
            continue
        seen.add(k)
        out.append(u)
        if len(out) >= n:
            break
    return out


class Collector:
    def __init__(self):
        self.groups = {}
        self.singles = []
        self.order = []

    def add(self, finding, source, group=True):
        code = finding.get("code") or finding.get("title") or "finding"
        urls = urls_of(finding)
        if code in {"shop-indexation", "link-suggestion"}:
            group = False
        if not group:
            self.singles.append((finding, source))
            return
        g = self.groups.get(code)
        if g is None:
            g = {"finding": dict(finding), "sources": [], "urls": [], "evidence": []}
            self.groups[code] = g
            self.order.append(code)
        if source not in g["sources"]:
            g["sources"].append(source)
        for u in urls:
            if wsg.norm(u) not in {wsg.norm(x) for x in g["urls"]}:
                g["urls"].append(u)
        if finding.get("evidence") not in (None, "", []) and len(g["evidence"]) < 4:
            g["evidence"].append(brief(finding.get("evidence"), 300))
        rank = SEVERITY_ORDER.get(finding.get("severity"), 9)
        if rank < SEVERITY_ORDER.get(g["finding"].get("severity"), 9):
            g["finding"]["severity"] = finding["severity"]
        if not g["finding"].get("fix") and finding.get("fix"):
            g["finding"]["fix"] = finding["fix"]
        if not g["finding"].get("owner") and finding.get("owner"):
            g["finding"]["owner"] = finding["owner"]

    def findings(self):
        out = []
        for code in self.order:
            g = self.groups[code]
            f = dict(g["finding"])
            f["url"] = g["urls"][:25]
            f["urls"] = g["urls"]
            if g["evidence"]:
                f["evidence"] = g["evidence"] if len(g["evidence"]) > 1 else g["evidence"][0]
            if len(g["urls"]) > 1 and not str(f.get("title", "")).endswith(")"):
                f["title"] = f"{f['title']} ({len(g['urls'])} URLs)"
            f["_sources"] = g["sources"]
            out.append(f)
        for f, source in self.singles:
            item = dict(f)
            item["_sources"] = [source]
            out.append(item)
        return out


def queue_from(findings, mode, access, writes):
    items = []
    for f in findings:
        owner = None
        ev = f.get("evidence")
        if isinstance(ev, dict):
            owner = ev.get("source_owner")
        item = assign(f, mode, access, writes, owner)
        item["source"] = f.get("_sources") or []
        items.append(item)
    items.sort(key=lambda i: (SEVERITY_ORDER.get(i["severity"], 9), GATE_ORDER.get(i["gate"], 9), i["title"]))
    for n, item in enumerate(items, 1):
        item["id"] = f"A{n}"
    return items


def render(report):
    q = report["queue"]
    counts = report["summary"]["severity"]
    gates = report["summary"]["gates"]
    lines = [
        f"# SEO + GEO audit — {report['site']}",
        "",
        report["stack_line"],
        "",
        f"**Mode: {report['mode']}.** {INSTRUCTIONS[report['mode']]}",
        "",
        "## Summary",
        "",
        f"{counts.get('critical', 0)} critical, {counts.get('high', 0)} high, {counts.get('medium', 0)} medium, "
        f"{counts.get('low', 0)} low. Queue: {gates.get('auto', 0)} auto, {gates.get('confirm', 0)} confirm, "
        f"{gates.get('human', 0)} human, {gates.get('handoff', 0)} handoff.",
        "",
    ]
    geo = report.get("geo") or {}
    if geo.get("score") is None:
        lines += ["GEO score: not measured.", ""]
    else:
        lines += [
            f"GEO score: {geo['score']} ({geo.get('grade')}), {geo.get('measured_weight')} of {geo.get('of_weight')} weight measured.",
            "",
        ]
        for p in geo.get("priorities") or []:
            lines.append(f"- {p['category']}: {p['points_available']} points still available")
        lines.append("")
    lines += ["## Conflicts", ""]
    if report["conflicts"]:
        for c in report["conflicts"]:
            lines.append(f"- **{c.get('severity', 'high')} {c.get('code')}.** {c.get('detail')}")
    else:
        lines.append("None recorded by wp-detect.")
    lines.append("")
    current = None
    labels = {
        "human": "## Needs a person",
        "confirm": "## Ready to draft or approve",
        "auto": "## Safe to apply after one backup confirmation",
        "handoff": "## Outside WordPress",
        "note": "## Notes",
    }
    shown = [i for i in q if i["code"] not in {c.get("code") for c in report["conflicts"]}]
    if not shown:
        lines += ["## Findings", "", "No further findings.", ""]
    for item in shown:
        if item["gate"] != current:
            current = item["gate"]
            lines += [labels.get(current, current), ""]
        urls = ", ".join(item["urls"][:5])
        if item["url_count"] > 5:
            urls += f" (+{item['url_count'] - 5})"
        lines.append(f"### {item['id']} · {item['severity']} · {item['title']}")
        lines.append("")
        if urls:
            lines.append(f"URLs: {urls}")
        if item.get("evidence") not in (None, "", []):
            lines.append(f"Evidence: {item['evidence'] if isinstance(item['evidence'], str) else json.dumps(item['evidence'], ensure_ascii=False)}")
        bits = [f"Owner: {item['owner']}" if item.get("owner") else None, f"Skill: {item['skill']}", f"Apply: {item['apply']}"]
        lines.append(" · ".join(b for b in bits if b))
        if item.get("fix"):
            lines.append(f"Fix: {item['fix']}")
        if item.get("question"):
            lines.append(f"Question: {item['question']}")
        lines.append("")
    lines += ["## Not checked", ""]
    if report["not_checked"]:
        lines += [f"- {n}" for n in report["not_checked"]]
    else:
        lines.append("Nothing skipped.")
    lines += ["", "## What ran", ""]
    for step in report["ran"]:
        extra = f" — {step['detail']}" if step.get("detail") else ""
        err = f" — {step['error']}" if step.get("error") else ""
        lines.append(f"- {step['name']}: {step['status']}{extra}{err}")
    lines += ["", f"JSON queue: {report['json_path']}", ""]
    return "\n".join(lines).rstrip() + "\n"


def audit(url, mode="review", wp=None, limit=None, keywords=None, gsc=None, measurement=None,
          no_ua_probe=False, no_probes=False, out=".wp-seo-geo"):
    mode = normalize_mode(mode)
    if wp and looks_secret(wp):
        raise SystemExit("the wp command looks like it contains a secret; keep credentials in the environment")
    out_dir = Path(out).resolve()
    os.environ["WP_SEO_GEO_DIR"] = str(out_dir)
    wsg.OUT_DIR = out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    depth = dict(DEPTH[mode])
    if limit:
        depth["limit"] = limit
    base = wsg.base_of(url)
    ran, not_checked = [], []
    bag = Collector()

    fp, fp_path = None, None
    try:
        if wp:
            fp = fingerprint_mod.run_wp(wp)
        else:
            import detect_url
            fp = detect_url.detect(url)
        fp_path = str(fingerprint_mod.save(fp, out_dir))
        ran.append({"name": "wp-detect", "status": "ok", "detail": fp_path})
    except (Exception, SystemExit) as e:
        ran.append({"name": "wp-detect", "status": "failed", "error": str(e)[:300]})
        raise RuntimeError(f"wp-detect failed: {e}") from e
    access = (fp or {}).get("source") or ("wp-cli" if wp else "url")
    writes = (fp or {}).get("writes") or {}
    woo = ((fp or {}).get("woocommerce") or {}).get("active")
    for c in (fp or {}).get("conflicts") or []:
        bag.add({
            "severity": c.get("severity") or "high",
            "code": c.get("code"),
            "title": c.get("detail") or c.get("code"),
            "evidence": {"blocks": c.get("blocks")},
            "owner": "see wp-detect",
            "fix": "Resolve this conflict before writes in the blocked areas.",
            "skill": "wp-detect",
        }, "wp-detect")

    crawl_args = [base, "--limit", str(depth["limit"]), "--workers", str(depth["workers"]), "--delay", str(depth["delay"])]
    if wp:
        crawl_args += ["--wp", wp]
    snap_path, snap = None, None
    try:
        crawl = run_json("crawl.py", crawl_args, timeout=1200)
        snap_path = crawl.get("snapshot")
        ran.append({"name": "crawl", "status": "ok", "detail": snap_path})
        if snap_path and Path(snap_path).exists():
            snap = wsg.load_json(snap_path)
    except (Exception, subprocess.TimeoutExpired) as e:
        ran.append({"name": "crawl", "status": "failed", "error": str(e)[:300]})
        not_checked.append(f"crawl: {e}")

    def take(name, script, args, timeout=600, group=True):
        try:
            data = run_json(script, args, timeout=timeout)
        except (Exception, subprocess.TimeoutExpired) as e:
            ran.append({"name": name, "status": "failed", "error": str(e)[:300]})
            not_checked.append(f"{name}: {e}")
            return None
        ran.append({"name": name, "status": "ok"})
        for f in data.get("findings") or []:
            bag.add(f, name, group=group)
        for line in data.get("not_checked") or []:
            if line not in not_checked:
                not_checked.append(line)
        return data

    if snap_path:
        site_args = [snap_path] + (["--wp", wp] if wp else []) + (["--no-probes"] if no_probes else [])
        take("wp-seo-audit", "site_audit.py", site_args, timeout=900)
        meta_args = [snap_path] + (["--gsc", gsc] if gsc else [])
        take("wp-meta-optimizer", "meta_audit.py", meta_args)
        link = take("wp-internal-links", "link_graph.py", [snap_path])
        for sug in (link or {}).get("suggestions") or []:
            target = sug.get("target")
            cands = sug.get("candidates") or []
            if not cands:
                bag.add({
                    "severity": "medium", "code": "link-orphan",
                    "title": "No internal link points at this page, and no existing sentence mentions it",
                    "url": target, "owner": "content", "skill": "wp-internal-links",
                    "fix": sug.get("note") or "Write a sentence in a related page that links here.",
                }, "wp-internal-links")
                continue
            for cand in cands[:3]:
                bag.add({
                    "severity": "low", "code": "link-suggestion",
                    "title": f"Add an internal link to {target}",
                    "url": cand.get("source"), "owner": "content", "skill": "wp-internal-links",
                    "evidence": {"phrase": cand.get("phrase"), "target": target, "source_owner": cand.get("source_owner"), "edit": cand.get("edit")},
                    "fix": "builder_content.php add_link, dry run first. The phrase must occur once in unlinked body text.",
                }, "wp-internal-links", group=False)
        schema_ok, schema_errors = 0, []
        for u in sample_urls(snap, depth["schema"], base):
            try:
                data = run_json("schema_check.py", [u])
            except (Exception, subprocess.TimeoutExpired) as e:
                schema_errors.append(f"{u}: {e}")
                continue
            schema_ok += 1
            for f in data.get("findings") or []:
                bag.add(f, "wp-schema")
        if schema_ok:
            ran.append({"name": "wp-schema", "status": "ok", "detail": f"{schema_ok} URL(s)"})
        if schema_errors:
            ran.append({"name": "wp-schema", "status": "failed", "error": "; ".join(schema_errors)[:300]})
            not_checked.append("schema check failed for: " + "; ".join(schema_errors)[:300])
    else:
        not_checked.append("on-page, meta, link, and schema checks need the crawl snapshot")

    sm_args = [base, "--sample", "8"] + (["--wp", wp] if wp else [])
    take("wp-sitemap-robots", "sitemap_check.py", sm_args, timeout=600)

    if woo:
        shop_args = [base, "--sample", str(depth["shop_sample"]), "--limit", "200"] + (["--wp", wp] if wp else [])
        take("wp-ecommerce-seo", "shop_audit.py", shop_args, timeout=900)
    else:
        ran.append({"name": "wp-ecommerce-seo", "status": "skipped", "detail": "WooCommerce is not active"})

    geo_args = [base, "--sample", str(depth["geo_sample"])] + (["--wp", wp] if wp else [])
    if measurement:
        geo_args += ["--measurement", measurement]
    if no_ua_probe:
        geo_args += ["--no-ua-probe"]
    geo = take("wp-geo-audit", "geo_audit.py", geo_args, timeout=1200)
    if not measurement:
        not_checked.append("brand and platform visibility: no observed answer-engine panel (wp-geo-measurement)")

    if keywords or gsc:
        if snap_path:
            kw_args = [snap_path] + (["--keywords", keywords] if keywords else []) + (["--gsc", gsc] if gsc else [])
            take("wp-keyword-research", "keyword_map.py", kw_args)
        else:
            not_checked.append("keyword map: crawl snapshot unavailable")
    else:
        ran.append({"name": "wp-keyword-research", "status": "skipped", "detail": "no keyword file or Search Console export"})
        not_checked.append("keyword map: no keyword file or Search Console export supplied")
    if not gsc:
        not_checked.append("click-through: no Search Console export supplied")

    if wp:
        try:
            mig = wsg.run_php(wp, "migration_check.php", "summary")
            leftover = mig.get("leftover_from") or []
            ran.append({"name": "wp-migration-check", "status": "ok", "detail": "leftover: " + (", ".join(leftover) if leftover else "none")})
            if leftover:
                bag.add({
                    "severity": "medium", "code": "leftover-meta",
                    "title": "Stored fields from a previous SEO plugin are still in the database",
                    "evidence": leftover, "owner": "seo-suite", "skill": "wp-migration-check",
                    "fix": "Run wp-migration-check compare, then copy chosen fields with seo_meta.php after a dry run.",
                }, "wp-migration-check")
        except Exception as e:
            ran.append({"name": "wp-migration-check", "status": "failed", "error": str(e)[:300]})
            not_checked.append(f"migration check: {e}")
    else:
        ran.append({"name": "wp-migration-check", "status": "skipped", "detail": "needs WP-CLI"})
        not_checked.append("leftover SEO-plugin data: needs WP-CLI")

    not_checked.append("content refresh briefs: per URL via wp-content-refresh, not run for the whole site")
    not_checked.append("Core Web Vitals: not measured by this pack")

    findings = bag.findings()
    items = queue_from(findings, mode, access, writes)
    # A link suggestion's source owner lives in evidence; re-apply dry-run-only now that we can see it.
    for item in items:
        ev = item.get("evidence")
        owner = ev.get("source_owner") if isinstance(ev, dict) else None
        if owner and str(owner).lower() in DRY_RUN_OWNERS and item["apply"] == "safe_write":
            item["apply"] = "dry-run-only"

    geo_summary = None
    if geo:
        geo_summary = {
            "score": geo.get("score"),
            "grade": geo.get("grade"),
            "measured_weight": geo.get("measured_weight"),
            "of_weight": geo.get("of_weight"),
            "label": geo.get("label"),
            "priorities": geo.get("priorities"),
            "categories": {k: {"weight": v.get("weight"), "score": v.get("score"), "status": v.get("status")}
                           for k, v in (geo.get("categories") or {}).items()},
            "saved": geo.get("saved"),
        }

    sev, gates = {}, {}
    for item in items:
        sev[item["severity"]] = sev.get(item["severity"], 0) + 1
        gates[item["gate"]] = gates.get(item["gate"], 0) + 1

    # Drop duplicate not_checked lines, keep order.
    seen, clean = set(), []
    for line in not_checked:
        if line not in seen:
            seen.add(line)
            clean.append(line)

    host = wsg.host_slug(base)
    stamp = time.strftime("%Y%m%d-%H%M")
    json_path = out_dir / f"full-audit-{host}-{stamp}.json"
    md_path = out_dir / f"full-audit-{host}-{stamp}.md"
    report = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mode": mode,
        "site": base,
        "stack_line": fingerprint_mod.stack_line(fp) if fp else f"access: {access}",
        "access": access,
        "wp": wp,
        "writes": writes,
        "fingerprint": fp_path,
        "crawl": snap_path,
        "geo": geo_summary,
        "conflicts": (fp or {}).get("conflicts") or [],
        "summary": {"severity": sev, "gates": gates, "items": len(items)},
        "queue": items,
        "not_checked": clean,
        "ran": ran,
        "agent": {
            "instructions": INSTRUCTIONS[mode],
            "caps": {"posts_and_pages": 25, "terms": 25, "products_and_categories": 10, "builder_items": 5, "settings": 1},
            "confirmation": "Apply needs the user's backup or staging sentence, verbatim, passed to safe_write.py --confirm. A bare yes is refused.",
        },
        "json_path": str(json_path),
        "markdown_path": str(md_path),
    }
    md_path.write_text(render(report))
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return report


def self_test():
    writes_open = {}
    cases = [
        ({"code": "search-indexable", "severity": "medium", "title": "Search is indexable"}, "blitz", "wp-cli", writes_open, "auto", "mechanical", False, "safe_write"),
        ({"code": "title-missing", "severity": "high", "title": "Missing title"}, "blitz", "wp-cli", writes_open, "confirm", "judgment", True, "safe_write"),
        ({"code": "schema-duplicate", "severity": "high", "title": "Duplicate Product"}, "blitz", "wp-cli", writes_open, "human", "decision", False, "none"),
        ({"code": "security-headers", "severity": "low", "title": "Headers"}, "blitz", "wp-cli", writes_open, "handoff", "handoff", False, "none"),
        ({"code": "search-indexable", "severity": "medium", "title": "Search"}, "strict", "wp-cli", writes_open, "human", "mechanical", False, "none"),
        ({"code": "title-missing", "severity": "high", "title": "Missing title"}, "guided", "wp-cli", writes_open, "confirm", "judgment", True, "safe_write"),
        ({"code": "title-missing", "severity": "high", "title": "Missing title"}, "review", "wp-cli", writes_open, "human", "judgment", False, "none"),
        ({"code": "image-alt", "severity": "medium", "title": "Alt"}, "blitz", "wp-cli", writes_open, "human", "decision", False, "none"),
        ({"code": "search-indexable", "severity": "medium", "title": "Search"}, "blitz", "url", writes_open, "confirm", "mechanical", False, "none"),
        ({"code": "totally-unknown-xyz", "severity": "low", "title": "Unknown"}, "blitz", "wp-cli", writes_open, "confirm", "judgment", True, "safe_write"),
        ({"code": "generator", "severity": "info", "title": "Generator"}, "blitz", "wp-cli", writes_open, "note", "note", False, "none"),
        ({"code": "search-indexable", "severity": "medium", "title": "Search"}, "blitz", "wp-cli", {"robots": False}, "human", "mechanical", False, "none"),
        ({"code": "shop-indexation", "severity": "high", "title": "Shop: Cart page is in the sitemap", "url": "https://x.test/cart/"}, "blitz", "wp-cli", writes_open, "auto", "mechanical", False, "safe_write"),
        ({"code": "shop-indexation", "severity": "medium", "title": "Shop: out of stock product in the sitemap", "url": "https://x.test/product/a"}, "blitz", "wp-cli", writes_open, "human", "decision", False, "none"),
        ({"code": "title-missing", "severity": "high", "title": "Missing title"}, "strict", "wp-cli", writes_open, "human", "judgment", False, "none"),
    ]
    failed = 0
    bricks = assign({"code": "link-suggestion", "severity": "low", "title": "Add a link"}, "blitz", "wp-cli", writes_open, source_owner="bricks")
    if bricks["apply"] == "dry-run-only" and bricks["gate"] == "auto":
        print("ok   blitz link-suggestion bricks -> auto dry-run-only")
    else:
        failed += 1
        print(f"FAIL bricks link-suggestion: {bricks['gate']} {bricks['apply']}")
    for finding, mode, access, writes, gate, cls, draft, apply in cases:
        item = assign(finding, mode, access, writes)
        ok = item["gate"] == gate and item["class"] == cls and item["draft"] is draft and item["apply"] == apply
        if not ok:
            failed += 1
            print(f"FAIL {mode} {finding['code']}: got gate={item['gate']} class={item['class']} draft={item['draft']} apply={item['apply']}")
        else:
            print(f"ok   {mode} {finding['code']} -> {gate}")
    if failed:
        raise SystemExit(f"{failed} classifier checks failed")
    print(f"self-test passed ({len(cases) + 1} checks)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--wp", help='WP-CLI prefix, e.g. "wp --path=/srv/site"')
    ap.add_argument("--mode", default="review", help="blitz (wild), guided, review (default), strict")
    ap.add_argument("--limit", type=int, help="crawl limit; overrides the mode default")
    ap.add_argument("--keywords", help="keyword file for wp-keyword-research")
    ap.add_argument("--gsc", help="Search Console export for click-through and keyword mapping")
    ap.add_argument("--measurement", help="geo_panel.py JSON with observed answer-engine results")
    ap.add_argument("--no-ua-probe", action="store_true")
    ap.add_argument("--no-probes", action="store_true")
    ap.add_argument("--out", default=os.environ.get("WP_SEO_GEO_DIR", ".wp-seo-geo"))
    ap.add_argument("--json", action="store_true", help="print the report JSON")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.url:
        ap.error("url is required")
    try:
        report = audit(
            args.url, mode=args.mode, wp=args.wp, limit=args.limit, keywords=args.keywords, gsc=args.gsc,
            measurement=args.measurement, no_ua_probe=args.no_ua_probe, no_probes=args.no_probes, out=args.out,
        )
    except (Exception, SystemExit) as e:
        if isinstance(e, SystemExit) and not isinstance(e.code, str):
            raise
        print(str(e), file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        raise SystemExit(1)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return
    s = report["summary"]
    print(report["stack_line"])
    print(f"mode: {report['mode']}  items: {s['items']}  {s['gates']}")
    print(f"report: {report['markdown_path']}")
    print(f"queue:  {report['json_path']}")


if __name__ == "__main__":
    main()
