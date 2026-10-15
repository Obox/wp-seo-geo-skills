#!/usr/bin/env python3
"""Prompt panel and share-of-citation for AI answer engines. No WordPress dependency, no network calls.

  python3 geo_panel.py init --brand "Acme" --domain acme.com --topics "widget cleaning,widget bearings" \\
      --competitor rival.com --competitor other.com [--engines chatgpt,perplexity,google-aio,gemini,copilot,claude]
  python3 geo_panel.py import PANEL.json results.csv     # rows observed by a person (or an allowed API export)
  python3 geo_panel.py score PANEL.json [--previous OLD_PANEL.json]
  python3 geo_panel.py referrals analytics.csv            # AI-referral sessions from a GA4/Matomo source export

results.csv columns: prompt_id, engine, date (YYYY-MM-DD), mentioned (yes/no: brand named in the answer),
cited_domains (";"-separated, in the order shown), answer_excerpt (optional, under 300 characters).

Scores (0-100, observed data only): brand = 60 x unbranded mention rate + 40 x share of citation among tracked
domains; platform = mean over engines of the rate at which the domain is cited. Answers vary by user, location, and
time: treat one run as a sample, compare runs with the same panel, and never present results as rankings.
"""
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

import wsg

ENGINES = ["chatgpt", "perplexity", "google-aio", "gemini", "copilot", "claude"]
TEMPLATES = [
    ("best", "What is the best {t}?", "commercial"),
    ("how", "How do I choose a {t}?", "informational"),
    ("what", "What should I know about {t}?", "informational"),
    ("vs", "Which {t} options do experts recommend, and why?", "comparison"),
]
# Query fan-out: answer engines split a question into sub-queries and cite pages that answer those. --fanout adds
# them so the panel shows which sub-questions the site is (not) cited for.
FANOUT = [("cost", "How much does {t} cost?"), ("mistakes", "What are common {t} mistakes?"), ("beginner", "{T} for beginners: where do I start?")]
AI_REFERRERS = [(r"chatgpt\.com|chat\.openai\.com", "chatgpt"), (r"perplexity\.ai", "perplexity"), (r"gemini\.google\.com|bard\.google\.com", "gemini"),
                (r"copilot\.microsoft\.com|bing\.com/chat|edgeservices\.bing\.com", "copilot"), (r"claude\.ai", "claude"),
                (r"chat\.deepseek\.com", "deepseek"), (r"(?:^|[/.])meta\.ai", "meta-ai"), (r"(?:^|[/.])you\.com", "you"), (r"(?:^|[/.])grok\.com|(?:^|[/.])x\.ai", "grok")]
BRANDED = [("brand-review", "Is {b} any good?"), ("brand-alt", "What are alternatives to {b}?")]


def dom(d):
    d = re.sub(r"^https?://", "", (d or "").strip().lower()).split("/")[0]
    return d[4:] if d.startswith("www.") else d


def cmd_init(a):
    topics = [t.strip() for t in a.topics.split(",") if t.strip()]
    prompts = []
    for t in topics:
        slug = re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')
        for key, tpl, intent in TEMPLATES:
            prompts.append({"id": f"{slug}-{key}", "text": tpl.format(t=t), "topic": t, "intent": intent, "branded": False})
        if a.fanout:
            for key, tpl in FANOUT:
                prompts.append({"id": f"{slug}-fo-{key}", "text": tpl.format(t=t, T=t[:1].upper() + t[1:]), "topic": t, "intent": "fan-out",
                                "branded": False, "parent": f"{slug}-what"})
    for key, tpl in BRANDED:
        prompts.append({"id": key, "text": tpl.format(b=a.brand), "topic": a.brand, "intent": "branded", "branded": True})
    panel = {"brand": a.brand, "domain": dom(a.domain), "competitors": [dom(c) for c in a.competitor or []],
             "engines": [e.strip() for e in a.engines.split(",")], "created": time.strftime("%Y-%m-%d"), "prompts": prompts, "results": [],
             "protocol": "Ask each prompt in a logged-out or fresh session, same country and language each run; record what the answer names and cites. "
                         "Edit the prompts to match how customers actually ask before the first run, then keep them fixed."}
    path = Path(a.out or wsg.OUT_DIR / f"panel-{panel['domain']}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(panel, indent=2, ensure_ascii=False))
    print(json.dumps({"saved": str(path), "prompts": len(prompts), "engines": panel["engines"], "csv_header": "prompt_id,engine,date,mentioned,cited_domains,answer_excerpt"}, indent=2))


def cmd_import(a):
    panel = wsg.load_json(a.panel)
    ids = {p["id"] for p in panel["prompts"]}
    added, skipped = 0, []
    with open(a.csv, newline="") as fh:
        for i, row in enumerate(csv.DictReader(fh), 2):
            if row.get("prompt_id") not in ids or not row.get("engine"):
                skipped.append({"line": i, "reason": "unknown prompt_id or missing engine"})
                continue
            panel["results"].append({"prompt_id": row["prompt_id"], "engine": row["engine"].strip().lower(), "date": (row.get("date") or "").strip(),
                                     "mentioned": (row.get("mentioned") or "").strip().lower() in ("yes", "y", "true", "1"),
                                     "cited_domains": [dom(d) for d in (row.get("cited_domains") or "").split(";") if d.strip()],
                                     "answer_excerpt": (row.get("answer_excerpt") or "")[:300]})
            added += 1
    Path(a.panel).write_text(json.dumps(panel, indent=2, ensure_ascii=False))
    print(json.dumps({"panel": a.panel, "added": added, "skipped": skipped, "results": len(panel["results"])}, indent=2))


def metrics(panel):
    me = panel["domain"]
    tracked = [me] + panel.get("competitors", [])
    branded = {p["id"] for p in panel["prompts"] if p.get("branded")}
    rows = panel["results"]
    unb = [r for r in rows if r["prompt_id"] not in branded]
    mention_rate = sum(r["mentioned"] for r in unb) / len(unb) if unb else None
    cited = lambda r, d: any(c == d or c.endswith("." + d) for c in r["cited_domains"])
    citation_rate = sum(cited(r, me) for r in rows) / len(rows) if rows else None
    counts = {d: sum(cited(r, d) for r in rows) for d in tracked}
    share = counts[me] / sum(counts.values()) if sum(counts.values()) else (0.0 if rows else None)
    positions = [next(i for i, c in enumerate(r["cited_domains"], 1) if c == me or c.endswith("." + me)) for r in rows if cited(r, me)]
    engines = {}
    for e in sorted({r["engine"] for r in rows}):
        er = [r for r in rows if r["engine"] == e]
        engines[e] = {"answers": len(er), "cited": sum(cited(r, me) for r in er), "citation_rate": round(sum(cited(r, me) for r in er) / len(er), 3),
                      "mention_rate": round(sum(r["mentioned"] for r in er if r["prompt_id"] not in branded) / max(1, sum(1 for r in er if r["prompt_id"] not in branded)), 3)}
    prompts = {}
    for p in panel["prompts"]:
        pr = [r for r in rows if r["prompt_id"] == p["id"]]
        if pr:
            top = {}
            for r in pr:
                for c in r["cited_domains"]:
                    top[c] = top.get(c, 0) + 1
            prompts[p["id"]] = {"text": p["text"], "answers": len(pr), "cited": sum(cited(r, me) for r in pr), "mentioned": sum(r["mentioned"] for r in pr),
                                "top_cited": sorted(top.items(), key=lambda kv: -kv[1])[:5]}
    summary = {"answers": len(rows), "engines_checked": list(engines), "dates": sorted({r["date"] for r in rows if r["date"]}),
               "unbranded_mention_rate": None if mention_rate is None else round(mention_rate, 3),
               "citation_rate": None if citation_rate is None else round(citation_rate, 3),
               "share_of_citation": None if share is None else round(share, 3), "citations_by_domain": counts,
               "average_citation_position": round(sum(positions) / len(positions), 2) if positions else None}
    scores = {"brand": None if mention_rate is None or share is None else 100 * (0.6 * mention_rate + 0.4 * share),
              "platform": None if not engines else 100 * sum(v["citation_rate"] for v in engines.values()) / len(engines)}
    return summary, engines, prompts, scores


def cmd_score(a):
    panel = wsg.load_json(a.panel)
    if not panel["results"]:
        print(json.dumps({"error": "no results yet: run the panel and import a CSV first"}))
        sys.exit(1)
    summary, engines, prompts, scores = metrics(panel)
    gaps = [{"prompt": v["text"], "competitors_cited": [d for d, _ in v["top_cited"] if d in panel.get("competitors", [])]}
            for v in prompts.values() if not v["cited"] and any(d in panel.get("competitors", []) for d, _ in v["top_cited"])]
    out = {"label": "Observed (sample of answer-engine responses; varies by user, location, and time)", "brand": panel["brand"], "domain": panel["domain"],
           "collected": ", ".join(summary["dates"][-2:]) if summary["dates"] else None, "summary": summary,
           "scores": {k: None if v is None else round(v, 1) for k, v in scores.items()}, "engines": engines, "prompts": prompts,
           "competitor_gaps": gaps, "missing": [{"prompt": p["id"], "engine": e} for p in panel["prompts"] for e in panel["engines"]
                                                 if not any(r["prompt_id"] == p["id"] and r["engine"] == e for r in panel["results"])][:50]}
    if a.previous:
        ps, _, _, psc = metrics(wsg.load_json(a.previous))
        out["trend"] = {k: None if summary.get(k) is None or ps.get(k) is None else round(summary[k] - ps[k], 3)
                        for k in ("unbranded_mention_rate", "citation_rate", "share_of_citation")}
        out["trend"].update({f"{k}_score": None if scores[k] is None or psc[k] is None else round(scores[k] - psc[k], 1) for k in scores})
    path = wsg.save_json(out, "geo-panel", "https://" + panel["domain"])
    out["saved"] = str(path)
    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_referrals(a):
    """Classify a referrer/source export (columns: source or referrer or session_source, and sessions)."""
    rows = list(csv.DictReader(open(a.csv, newline="")))
    if not rows:
        print(json.dumps({"error": "empty CSV"}))
        sys.exit(1)
    cols = {c.lower().strip(): c for c in rows[0]}
    src = next((cols[c] for c in ("session source", "session_source", "source", "referrer", "session source / medium", "source / medium") if c in cols), None)
    ses = next((cols[c] for c in ("sessions", "visits", "users", "count") if c in cols), None)
    if not src or not ses:
        print(json.dumps({"error": "need a source/referrer column and a sessions column", "columns": list(rows[0])}))
        sys.exit(1)
    total, engines = 0, {}
    for r in rows:
        n = int(float(re.sub(r"[^\d.]", "", r[ses]) or 0))
        total += n
        who = next((e for rx, e in AI_REFERRERS if re.search(rx, r[src] or "", re.I)), None)
        if who:
            engines[who] = engines.get(who, 0) + n
    ai = sum(engines.values())
    print(json.dumps({"label": "Observed (analytics export; AI apps that strip the referrer show up as direct traffic)",
                      "sessions": total, "ai_sessions": ai, "ai_share": round(ai / total, 4) if total else None,
                      "by_engine": dict(sorted(engines.items(), key=lambda kv: -kv[1])),
                      "ga4_regex": "|".join(rx for rx, _ in AI_REFERRERS)}, indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--brand", required=True)
    i.add_argument("--domain", required=True)
    i.add_argument("--topics", required=True, help="comma-separated topics or product categories")
    i.add_argument("--competitor", action="append")
    i.add_argument("--engines", default=",".join(ENGINES))
    i.add_argument("--fanout", action="store_true", help="add query fan-out sub-questions per topic")
    i.add_argument("--out")
    m = sub.add_parser("import")
    m.add_argument("panel")
    m.add_argument("csv")
    s = sub.add_parser("score")
    s.add_argument("panel")
    s.add_argument("--previous")
    r = sub.add_parser("referrals")
    r.add_argument("csv")
    a = ap.parse_args()
    {"init": cmd_init, "import": cmd_import, "score": cmd_score, "referrals": cmd_referrals}[a.cmd](a)


if __name__ == "__main__":
    main()
