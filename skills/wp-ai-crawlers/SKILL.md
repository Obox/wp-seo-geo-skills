---
name: wp-ai-crawlers
description: >
  Shows which AI crawlers can reach a WordPress site and why: OpenAI (OAI-SearchBot, GPTBot, ChatGPT-User), Anthropic
  (Claude-SearchBot, ClaudeBot, Claude-User), Perplexity, Google-Extended, Applebot-Extended, Meta, Common Crawl, and
  others, plus Googlebot and Bingbot, which feed AI Overviews and Copilot. Checks the robots.txt group that decides each
  one, page-level noai and nosnippet directives, firewalls or security plugins refusing crawler user agents, and
  Cloudflare's managed robots.txt. Drafts a policy (allow AI search, block training, or open or closed) and applies it
  through the SEO suite's robots.txt editor after review. Use when the user asks "is ChatGPT blocked", "block AI
  training but stay in AI search", "allow GPTBot", "robots.txt for AI bots", or "why don't AI tools see my site".
license: Apache-2.0
---

# wp-ai-crawlers

Search crawlers, training crawlers, and user-initiated fetchers are separate bots with separate tokens. Blocking training (GPTBot, ClaudeBot, Google-Extended) does not remove a site from AI search; blocking `User-agent: *` or Googlebot does. Most accidents come from a wildcard rule, a security plugin, or a CDN, not from a deliberate choice.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

Run `wp-detect`. Load `shared/safety.md`, `shared/output.md`, and the suite adapter's **robots.txt** section. A physical `robots.txt` (conflict `physical-robots-txt`) overrides every suite editor.

## 2. Check

```bash
S=../wp-detect/scripts
python3 $S/ai_crawlers.py https://example.com --wp "wp --path=/srv/site"
python3 $S/ai_crawlers.py https://example.com --wp "..." --policy search      # + draft robots.txt for a policy
```

Per crawler: `purpose` (search, user, training, token, engine, other), `robots` (allowed, partial, blocked), `decided_by` (its own group, `User-agent: *`, or no rules), access per sample path (home, a post, a product, uploads), and the vendor docs link with the date it was checked. Also `pages` (meta robots, bot-specific meta, X-Robots-Tag), `ua_probe` (a request with each crawler's user agent compared with a normal one), `llms_txt` status, and `editor` (with `--wp`: which suite editor can take the rules, or why not). Matching follows RFC 9309: longest path wins, Allow wins ties, `*` and `$` supported, the most specific user-agent group applies alone.

Add `--no-ua-probe` if the user does not want requests sent with crawler user agents. The probe is indicative: real crawlers come from published IP ranges, and some firewalls check them.

## 3. Interpret

| Code | Meaning | Owner |
|---|---|---|
| `engine-blocked` | Googlebot or Bingbot blocked: out of Google Search, AI Overviews, AI Mode, Bing, and Copilot | Suite robots editor, critical |
| `ai-search-blocked` | OAI-SearchBot, Claude-SearchBot, or PerplexityBot blocked. High when `User-agent: *` decided it (accident); review when a named group did (likely deliberate) | Suite robots editor |
| `ai-user-blocked` | ChatGPT-User, Claude-User, Perplexity-User blocked; vendors say robots.txt may not apply to user fetches | Review |
| `ai-training-blocked` | Training crawlers or tokens blocked | Info: a policy choice |
| `ai-path-blocked` | Some sample paths (often `/wp-content/uploads/` or product URLs) blocked | Suite robots editor |
| `ua-blocked` | The site refuses a crawler user agent (403, 429, challenge page) | Security plugin, firewall, or CDN bot rules; not robots.txt |
| `cloudflare-managed-robots` | Cloudflare prepends its own block to robots.txt | Cloudflare dashboard (AI Crawl Control); WordPress cannot remove it |
| `robots-physical` | A physical file exists; suite editors are ignored | The user edits or removes the file |
| `noai-directive`, `nosnippet`, `home-noindex` | Page-level directives. `noai` is not a standard; `nosnippet` removes the page from AI Overviews and snippets | Suite per-post robots settings |
| `content-signal-unknown` | Content-Signal line with keys outside the IETF draft | Suite robots editor |

## 4. Choose a policy (the user decides)

| Policy | Search and user bots | Training bots and tokens | Typical for |
|---|---|---|---|
| `search` | Allowed | Blocked | Most businesses: visible in AI answers, content not used for training |
| `open` | Allowed | Allowed | Publishers seeking maximum reach |
| `closed` | Blocked | Blocked | Paywalled or licensed content (accepts losing AI search visibility) |

Googlebot and Bingbot are never blocked by a policy. Google-Extended affects Gemini training and grounding only, not Search or AI Overviews.

## 5. Apply (only after approval)

One change set (`shared/safety.md`). The draft in `proposal` replaces only named AI groups, keeps every other line and the Sitemap lines, and lists multi-agent groups it could not split under `manual_groups`.

```bash
python3 $S/ai_crawlers.py https://example.com --wp "..." --policy search --no-ua-probe > crawlers.json
B=$(python3 -c 'import json,sys,base64; print(base64.b64encode(json.load(open(sys.argv[1]))["proposal"]["proposed_robots_txt"].encode()).decode())' crawlers.json)
wp eval-file $S/suite_settings.php robots b64:$B                 # dry run: before, after, diff
printf '{"changes":[{"script":"suite_settings.php","args":["robots","b64:%s"]}]}' "$B" > .wp-seo-geo/changes.json
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply --confirm "<backup or staging statement>"
curl -s https://example.com/robots.txt                           # served file; undo: safe_write.py --rollback <file>
```

`suite_settings.php` writes Rank Math, Slim SEO, SureRank, and AIOSEO (AIOSEO stores Allow and Disallow per user agent and merges them with the core output). It refuses Yoast (its editor writes a physical file), SEOPress free, SiteSEO, TSF, and sites with a physical file: hand those users the lines. Once written, the editor content replaces the virtual robots.txt, so WooCommerce's or core's dynamic lines become static text; that is why the proposal starts from the served file. `ua-blocked` and Cloudflare findings are fixed outside WordPress: give the exact setting and verify by re-running the probe.

## 6. Report

Stack line; the crawler table grouped by purpose; findings worst first; the chosen policy and diff; after writes, the served file and the rollback command.

## Rules

- Never create, overwrite, or delete a physical robots.txt; never edit `.htaccess`, server, or CDN config.
- Robots rules control crawling, not indexing or training already done.
- Re-check vendor docs when a token's `source` is "docs-only"; crawler names change.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/tune/technical-seo-checker` LLM crawler reference (commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0) and zubair-trabzada/geo-seo-claude `geo-crawlers` (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten for WordPress; kept the crawler list and access map, re-verified OpenAI, Anthropic, Perplexity, and Google tokens against vendor docs and classified each by purpose; added RFC 9309 matching, page-level and header directives, user-agent probing, Cloudflare managed robots detection, policy drafts that preserve other rules, and writes through the SEO suite's robots editor with dry run, read-back, and rollback.
