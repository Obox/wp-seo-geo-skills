#!/usr/bin/env python3
"""AI crawler access for a WordPress site: what robots.txt, page-level robots, response headers, and the server or
CDN actually let each AI crawler do. Read-only. Optionally drafts robots.txt rules for a policy (never writes them).

  python3 ai_crawlers.py https://example.com
  python3 ai_crawlers.py https://example.com --wp "wp --path=/srv/site"      # + physical vs virtual robots.txt, suite editor
  python3 ai_crawlers.py https://example.com --policy search                 # draft: allow search and user fetches, block training
  python3 ai_crawlers.py https://example.com --policy open|closed --no-ua-probe

Per crawler: effective robots.txt access for / and sample paths (RFC 9309 longest match), which group decided it,
page-level noai / bot-specific meta and X-Robots-Tag, and a live request with the crawler's user agent to spot a
firewall or security plugin answering 403, 429, or a challenge. Also: Cloudflare managed robots.txt, Content-Signal
lines, and llms.txt presence (details in llmstxt.py).
"""
import argparse
import difflib
import json
import re
import urllib.parse

import wsg
from fetch import fetch

# Purpose: search (an AI search index), user (fetch on a user's request; robots.txt may not apply), training,
# token (robots.txt control token, no own crawler), engine (classic search crawler whose index also feeds AI answers).
# "vendor docs 2026-10-15" = re-read on that date; "docs-only" = from upstream lists, not re-checked.
BOTS = [
    {"token": "OAI-SearchBot", "operator": "OpenAI", "purpose": "search", "product": "ChatGPT search results", "source": "vendor docs 2026-10-15", "docs": "https://platform.openai.com/docs/bots"},
    {"token": "GPTBot", "operator": "OpenAI", "purpose": "training", "product": "OpenAI model training", "source": "vendor docs 2026-10-15", "docs": "https://platform.openai.com/docs/bots"},
    {"token": "ChatGPT-User", "operator": "OpenAI", "purpose": "user", "product": "Pages a ChatGPT user asks it to open", "source": "vendor docs 2026-10-15", "docs": "https://platform.openai.com/docs/bots"},
    {"token": "Claude-SearchBot", "operator": "Anthropic", "purpose": "search", "product": "Claude search results", "source": "vendor docs 2026-10-15", "docs": "https://support.claude.com/en/articles/8896518"},
    {"token": "ClaudeBot", "operator": "Anthropic", "purpose": "training", "product": "Anthropic model training", "source": "vendor docs 2026-10-15", "docs": "https://support.claude.com/en/articles/8896518"},
    {"token": "Claude-User", "operator": "Anthropic", "purpose": "user", "product": "Pages a Claude user asks it to open", "source": "vendor docs 2026-10-15", "docs": "https://support.claude.com/en/articles/8896518"},
    {"token": "PerplexityBot", "operator": "Perplexity", "purpose": "search", "product": "Perplexity search results (not used for training)", "source": "vendor docs 2026-10-15", "docs": "https://docs.perplexity.ai/guides/bots"},
    {"token": "Perplexity-User", "operator": "Perplexity", "purpose": "user", "product": "Pages a Perplexity user's question needs", "source": "vendor docs 2026-10-15", "docs": "https://docs.perplexity.ai/guides/bots"},
    {"token": "Google-Extended", "operator": "Google", "purpose": "token", "product": "Gemini training and grounding; no effect on Google Search or AI Overviews", "source": "vendor docs 2026-10-15", "docs": "https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers"},
    {"token": "Googlebot", "operator": "Google", "purpose": "engine", "product": "Google Search, including AI Overviews and AI Mode", "source": "vendor docs 2026-10-15", "docs": "https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers"},
    {"token": "Bingbot", "operator": "Microsoft", "purpose": "engine", "product": "Bing, which also grounds Copilot answers", "source": "docs-only", "docs": "https://www.bing.com/webmasters/help/which-crawlers-does-bing-use-8c184ec0"},
    {"token": "GoogleOther", "operator": "Google", "purpose": "other", "product": "Google research and one-off crawls; no product", "source": "vendor docs 2026-10-15", "docs": "https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers"},
    {"token": "Applebot-Extended", "operator": "Apple", "purpose": "token", "product": "Apple Intelligence training; Applebot (Siri, Spotlight) unaffected", "source": "docs-only", "docs": "https://support.apple.com/en-us/119829"},
    {"token": "meta-externalagent", "operator": "Meta", "purpose": "training", "product": "Meta AI training and indexing", "source": "docs-only", "docs": "https://developers.facebook.com/docs/sharing/webmasters/web-crawlers"},
    {"token": "meta-externalfetcher", "operator": "Meta", "purpose": "user", "product": "Pages a Meta AI user asks for", "source": "docs-only", "docs": "https://developers.facebook.com/docs/sharing/webmasters/web-crawlers"},
    {"token": "Amazonbot", "operator": "Amazon", "purpose": "other", "product": "Alexa and Amazon AI answers", "source": "docs-only", "docs": "https://developer.amazon.com/amazonbot"},
    {"token": "CCBot", "operator": "Common Crawl", "purpose": "training", "product": "Common Crawl dataset used by many model trainers", "source": "docs-only", "docs": "https://commoncrawl.org/ccbot"},
    {"token": "Bytespider", "operator": "ByteDance", "purpose": "training", "product": "ByteDance models", "source": "docs-only", "docs": ""},
    {"token": "cohere-ai", "operator": "Cohere", "purpose": "training", "product": "Cohere models", "source": "docs-only", "docs": ""},
    {"token": "DuckAssistBot", "operator": "DuckDuckGo", "purpose": "search", "product": "DuckDuckGo AI answers", "source": "docs-only", "docs": "https://duckduckgo.com/duckduckgo-help-pages/results/duckassistbot"},
    {"token": "MistralAI-User", "operator": "Mistral", "purpose": "user", "product": "Le Chat user fetches", "source": "docs-only", "docs": ""},
]
TOKENS = [b["token"] for b in BOTS]

UA_PROBE = {"GPTBot": "gptbot", "OAI-SearchBot": "oai-searchbot", "ChatGPT-User": "chatgpt-user", "ClaudeBot": "claudebot",
            "PerplexityBot": "perplexitybot", "Googlebot": "googlebot", "Bingbot": "bingbot"}

POLICIES = {
    "search": {"allow": ("search", "user", "engine"), "block": ("training", "token")},
    "open": {"allow": ("search", "user", "engine", "training", "token", "other"), "block": ()},
    "closed": {"allow": ("engine",), "block": ("search", "user", "training", "token", "other")},
}

CHALLENGE = re.compile(r"cf-chl|just a moment\.\.\.|attention required|captcha|wordfence|access denied|sucuri|imunify|request blocked", re.I)


# --------------------------------------------------------------------------- robots.txt (RFC 9309)

def parse_robots(body):
    """List of groups [{agents: [lower], rules: [(allow|disallow, path)], line}] in file order."""
    groups, cur, last_agent = [], None, False
    for n, raw in enumerate((body or "").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if not last_agent:
                cur = {"agents": [], "rules": [], "line": n}
                groups.append(cur)
            cur["agents"].append(v.lower())
            last_agent = True
        elif k in ("allow", "disallow") and cur is not None:
            cur["rules"].append((k, v))
            last_agent = False
        else:
            last_agent = False
    return groups


def group_for(groups, token):
    """Rules that apply to a crawler: every group naming its token (merged), else every '*' group (merged)."""
    t = token.lower()
    own = [g for g in groups if t in g["agents"]]
    if own:
        return "own", [r for g in own for r in g["rules"]], own
    star = [g for g in groups if "*" in g["agents"]]
    if star:
        return "*", [r for g in star for r in g["rules"]], star
    return "none", [], []


def _pattern(path):
    rx = re.escape(path).replace(r"\*", ".*")
    if rx.endswith(r"\$"):
        rx = rx[:-2] + "$"
    return re.compile(rx)


def allowed(rules, path):
    """Longest matching rule wins; Allow wins a tie; an empty Disallow allows everything."""
    best, verdict = -1, True
    for kind, pat in rules:
        if kind == "disallow" and pat == "":
            continue
        if _pattern(pat).match(path):
            L = len(pat)
            if L > best or (L == best and kind == "allow"):
                best, verdict = L, kind == "allow"
    return verdict


def content_signals(body):
    out = []
    for line in (body or "").splitlines():
        m = re.match(r"(?i)\s*content-signal\s*:\s*(.+)", line)
        if m:
            pairs = {}
            for part in m.group(1).split(","):
                if "=" in part:
                    k, v = [x.strip().lower() for x in part.split("=", 1)]
                    pairs[k] = v
            out.append({"line": line.strip(), "signals": pairs,
                        "unknown": [k for k in pairs if k not in ("search", "ai-input", "ai-train", "ai-retrieval", "ai-personalization")]})
    return out


def propose(body, policy):
    """Served robots.txt with AI-specific groups for listed tokens replaced by one section for the policy."""
    want = POLICIES[policy]
    lines = (body or "").splitlines()
    groups = parse_robots(body)
    listed = {t.lower() for t in TOKENS if t != "Googlebot" and t != "Bingbot"}
    drop, manual = set(), []
    for g in groups:
        named = [a for a in g["agents"] if a in listed]
        if not named:
            continue
        if len(named) != len(g["agents"]):
            manual.append({"line": g["line"], "agents": g["agents"]})
            continue
        drop.add(g["line"])
    starts = [g["line"] for g in groups] + [len(lines) + 1]
    remove = set()
    for i, g in enumerate(groups):
        if g["line"] in drop:
            remove |= set(range(g["line"], starts[i + 1]))
    keep = [raw for n, raw in enumerate(lines, 1) if n not in remove or raw.strip().lower().startswith("sitemap:")]
    rest = parse_robots("\n".join(keep))
    star = [r for g in rest if "*" in g["agents"] for r in g["rules"]]
    star_rest = [r for r in star if not (r[0] == "disallow" and r[1] in ("/", "/*"))]
    section = ["", "# AI crawlers (policy: %s)" % policy]
    for b in BOTS:
        if b["purpose"] == "engine":
            continue
        if b["purpose"] in want["block"]:
            section += [f"User-agent: {b['token']}", "Disallow: /", ""]
        elif b["purpose"] in want["allow"] and not allowed(star, "/"):
            # A named group stops inheriting User-agent: *, so carry its other rules across.
            section += [f"User-agent: {b['token']}"] + [f"{k.capitalize()}: {v}" for k, v in star_rest] + ["Allow: /", ""]
    text = "\n".join(keep).rstrip() + "\n" + "\n".join(section).rstrip() + "\n"
    return text, [ln for ln in section if ln != ""], manual


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--wp")
    ap.add_argument("--sample", type=int, default=4, help="pages checked for meta and header directives")
    ap.add_argument("--policy", choices=sorted(POLICIES))
    ap.add_argument("--no-ua-probe", action="store_true")
    args = ap.parse_args()
    base = wsg.base_of(args.url)
    F, not_checked = [], []

    settings, editor = {}, None
    if args.wp:
        try:
            settings = wsg.run_php(args.wp, "wp_object.php", "settings")
            st = wsg.run_php(args.wp, "suite_settings.php", "get")
            editor = {"suite": st.get("suite"), **{k: v for k, v in (st.get("robots") or {}).items() if k != "content"}}
        except RuntimeError as e:
            not_checked.append(f"WordPress settings: {str(e)[:200]}")
    else:
        not_checked.append("physical versus virtual robots.txt (needs WP-CLI)")

    r = fetch(base + "/robots.txt")
    body = r["body"] if r["status"] == 200 else ""
    groups = parse_robots(body)
    origin = "physical file" if settings.get("physical_robots_txt") else ("virtual (WordPress)" if settings else "unknown")

    # Sample paths: home, one post-like URL, one product, uploads.
    sm = wsg.sitemap_discover(base, body)
    urls = sm.get("urls") or []
    samples = [base + "/"]
    for rx in (r"^/product/", r"^/(?!product|product-category|category|tag|shop|cart|checkout|my-account)[^/]+/?$"):
        u = next((u for u in urls if re.search(rx, urllib.parse.urlparse(u).path) and wsg.norm(u) != wsg.norm(base + "/")), None)
        if u:
            samples.append(u)
    paths = sorted({urllib.parse.urlparse(u).path or "/" for u in samples} | {"/wp-content/uploads/"})

    table = []
    for b in BOTS:
        source, rules, gs = group_for(groups, b["token"])
        access = {p: allowed(rules, p) for p in paths}
        root = access.get("/", True)
        state = "blocked" if not root else ("partial" if not all(access.values()) else "allowed")
        table.append({"token": b["token"], "operator": b["operator"], "purpose": b["purpose"], "product": b["product"],
                      "robots": state, "decided_by": {"own": "its own group", "*": "User-agent: *", "none": "no rules"}[source],
                      "group_lines": [g["line"] for g in gs], "paths": access, "source": b["source"]})

    by = {t["token"]: t for t in table}
    if r["status"] != 200:
        F.append(wsg.finding("medium", "robots.txt not served; crawlers assume everything is allowed", base + "/robots.txt", f"HTTP {r['status']}", "server", code="robots-missing"))
    for t in table:
        if t["purpose"] == "engine" and t["robots"] == "blocked":
            F.append(wsg.finding("critical", f"{t['token']} is blocked: the site drops out of {t['product']}", base + "/robots.txt", t["decided_by"], "seo-suite", code="engine-blocked"))
    blocked_search = [t["token"] for t in table if t["purpose"] == "search" and t["robots"] == "blocked"]
    if blocked_search:
        sev = "high" if t_all_star(by, blocked_search) else "review"
        F.append(wsg.finding(sev, "AI search crawlers blocked: the site cannot be cited in those answer engines", base + "/robots.txt", blocked_search, "seo-suite",
                             "Confirm intent. A User-agent: * block hits them by accident; a named group is usually deliberate", "ai-search-blocked"))
    blocked_user = [t["token"] for t in table if t["purpose"] == "user" and t["robots"] == "blocked"]
    if blocked_user:
        F.append(wsg.finding("review", "User-initiated AI fetchers blocked (vendors say robots.txt may not apply to them)", base + "/robots.txt", blocked_user, "seo-suite", code="ai-user-blocked"))
    blocked_train = [t["token"] for t in table if t["purpose"] in ("training", "token") and t["robots"] == "blocked"]
    if blocked_train:
        F.append(wsg.finding("info", "Training crawlers or tokens blocked (a policy choice, not an error)", base + "/robots.txt", blocked_train, "seo-suite", code="ai-training-blocked"))
    partial = [t["token"] for t in table if t["robots"] == "partial"]
    if partial:
        F.append(wsg.finding("medium", "Some sample paths are blocked for these crawlers", base + "/robots.txt",
                             {t: [p for p, ok in by[t]["paths"].items() if not ok] for t in partial[:8]}, "seo-suite", code="ai-path-blocked"))
    if re.search(r"(?i)#\s*BEGIN Cloudflare Managed", body):
        F.append(wsg.finding("high", "Cloudflare prepends a managed robots.txt block (not in WordPress)", base + "/robots.txt", owner="CDN",
                             fix="Cloudflare dashboard → AI Crawl Control / managed robots.txt. WordPress editors cannot remove it", code="cloudflare-managed-robots"))
    if settings.get("physical_robots_txt"):
        F.append(wsg.finding("info", "Physical robots.txt file: SEO suite robots editors are ignored", base + "/robots.txt", owner="server", code="robots-physical"))
    if settings.get("blog_public") == 0:
        F.append(wsg.finding("critical", "Search engines discouraged (blog_public = 0)", base, owner="WordPress settings", code="blog-public-off"))
    signals = content_signals(body)
    for s in signals:
        if s["unknown"]:
            F.append(wsg.finding("low", "Content-Signal line has unknown keys (IETF draft)", base + "/robots.txt", s, "seo-suite", code="content-signal-unknown"))

    # Page-level directives
    pages = []
    for u in wsg.sample_urls(urls, args.sample, base + "/") if urls else samples[: args.sample]:
        pr = fetch(u)
        if pr["status"] != 200 or "html" not in pr["headers"].get("content-type", ""):
            continue
        metas = [(m.group(1).lower(), m.group(2)) for m in re.finditer(r'<meta[^>]+name=["\']([^"\']+)["\'][^>]*content=["\']([^"\']*)', pr["body"][:200000], re.I)]
        bot_meta = {n: c for n, c in metas if n in {t.lower() for t in TOKENS} or n in ("robots", "googlebot", "bingbot")}
        xr = pr["headers"].get("x-robots-tag") or ""
        flags = sorted({w for w in re.findall(r"no(?:ai|imageai|index|snippet)", ",".join(bot_meta.values()) + "," + xr, re.I)})
        pages.append({"url": u, "meta": bot_meta, "x_robots": xr or None, "flags": flags})
        if re.search(r"\bnoai\b|\bnoimageai\b", ",".join(bot_meta.values()) + xr, re.I):
            F.append(wsg.finding("info", "Page sets noai / noimageai (not a standard directive; most AI crawlers ignore it)", u, flags, "seo-suite", code="noai-directive"))
        if re.search(r"nosnippet", ",".join(v for k, v in bot_meta.items() if k in ("robots", "googlebot")) + xr, re.I):
            F.append(wsg.finding("medium", "nosnippet keeps the page out of Google AI Overviews and snippets", u, flags, "seo-suite", code="nosnippet"))
        if "noindex" in ",".join(v for k, v in bot_meta.items() if k == "robots").lower() and wsg.norm(u) == wsg.norm(base + "/"):
            F.append(wsg.finding("critical", "Home page is noindex", u, owner="seo-suite", code="home-noindex"))

    # Live user-agent probe
    probes = []
    if not args.no_ua_probe:
        ref = fetch(base + "/")
        for token, key in UA_PROBE.items():
            pr = fetch(base + "/", ua=key)
            blocked = pr["status"] in (401, 403, 406, 429, 503) or (pr["status"] == 200 and ref["status"] == 200 and CHALLENGE.search(pr["body"][:20000]) and not CHALLENGE.search(ref["body"][:20000]))
            probes.append({"token": token, "status": pr["status"], "default_status": ref["status"], "blocked": bool(blocked)})
            if blocked:
                F.append(wsg.finding("high", f"Requests with the {token} user agent are refused (HTTP {pr['status']}) while a normal request gets {ref['status']}", base + "/",
                                     owner="server or security plugin", fix="Allow the crawler in the firewall, CDN bot rules, or security plugin (verify by the vendor's published IP ranges)", code="ua-blocked"))
        not_checked.append("UA probe is indicative: real crawlers come from published IP ranges, which some firewalls verify")
    else:
        not_checked.append("live user-agent probe (--no-ua-probe)")

    llms = fetch(base + "/llms.txt", follow=False)

    out = {"base": base, "robots_txt": {"status": r["status"], "origin": origin, "groups": len(groups), "content_signals": signals,
                                        "cloudflare_managed": bool(re.search(r"(?i)#\s*BEGIN Cloudflare Managed", body))},
           "editor": editor, "paths_checked": paths, "crawlers": table, "pages": pages, "ua_probe": probes,
           "llms_txt": {"status": llms["status"], "content_type": llms["headers"].get("content-type")},
           "findings": wsg.sort_findings(F), "not_checked": not_checked}
    if args.policy:
        text, section, manual = propose(body, args.policy)
        out["proposal"] = {"policy": args.policy, "section": section, "manual_groups": manual, "proposed_robots_txt": text,
                           "diff": "".join(difflib.unified_diff(body.splitlines(True), text.splitlines(True), "robots.txt (served)", "robots.txt (proposed)")),
                           "note": "Draft only. Apply with suite_settings.php robots b64:<proposed_robots_txt> (dry run, then apply) when the editor is writable; "
                                   "otherwise hand the lines to the user. Never as a physical file."}
    print(json.dumps(out, indent=2, ensure_ascii=False))


def t_all_star(by, tokens):
    return all(by[t]["decided_by"] == "User-agent: *" for t in tokens)


if __name__ == "__main__":
    main()
