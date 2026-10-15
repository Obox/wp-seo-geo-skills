---
name: wp-geo-measurement
description: >
  Measures whether AI answer engines actually mention and cite a brand: builds a fixed prompt panel from the site's
  topics (with optional query fan-out sub-questions and branded prompts), records which domains ChatGPT, Perplexity,
  Google AI Overviews, Gemini, Copilot, and Claude cite for each prompt, and computes mention rate, citation rate, share
  of citation against named competitors, average citation position, per-engine coverage, competitor gaps, and the trend
  between runs. Also classifies AI-referral sessions from an analytics export. Works for any site; no WordPress access
  needed. Use when the user asks "does ChatGPT recommend us", "AI share of voice", "track AI citations", "brand mentions
  in AI answers", or "AI referral traffic".
license: Apache-2.0
---

# wp-geo-measurement

The only skill in the pack that produces Observed GEO data. Everything else estimates readiness. Its scores feed `wp-geo-audit` (brand and platform categories) through `--measurement`.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only.

## 1. Build the panel

```bash
S=../wp-detect/scripts
python3 $S/geo_panel.py init --brand "Acme" --domain acme.com --topics "widget cleaning,widget bearings" \
  --competitor rival.com --competitor other.com --fanout [--engines chatgpt,perplexity,google-aio,gemini,copilot,claude]
```

Topics come from `wp-keyword-research` clusters, the shop's top categories, or the user. The template writes four unbranded prompts per topic (best, how to choose, what to know, expert picks), three fan-out sub-questions with `--fanout` (cost, mistakes, beginners), and two branded prompts. Rewrite the prompts with the user so they sound like real customers, then freeze them: changing prompts breaks the trend.

## 2. Collect answers

Collection is done by a person, or by an API or connector the user is entitled to use. The pack makes no calls to answer engines and does not scrape them. Protocol (stored in the panel):

- fresh or logged-out session, same country, language, and device type every run;
- for each prompt and engine: did the answer name the brand (`mentioned`), and which domains were cited, in order (`cited_domains`);
- Google AI Overviews: note when no overview appears (leave `cited_domains` empty).

Record one CSV row per prompt and engine: `prompt_id,engine,date,mentioned,cited_domains,answer_excerpt` (`cited_domains` separated by `;`). Then:

```bash
python3 $S/geo_panel.py import .wp-seo-geo/panel-acme.com.json results.csv
python3 $S/geo_panel.py score .wp-seo-geo/panel-acme.com.json [--previous last-month-panel.json]
```

## 3. Metrics

| Metric | Definition |
|---|---|
| `unbranded_mention_rate` | Share of unbranded answers that name the brand |
| `citation_rate` | Share of all answers that cite the domain (subdomains count) |
| `share_of_citation` | Domain's citations over all citations to the tracked domains (brand plus competitors) |
| `average_citation_position` | Position of the domain among cited sources, when cited |
| `engines` | Per engine: answers, cited, citation and mention rates |
| `competitor_gaps` | Prompts where a competitor is cited and the brand is not: the content to build or improve |
| `missing` | Prompt and engine pairs not yet collected |
| `scores.brand` | 60 x unbranded mention rate + 40 x share of citation (0-100) |
| `scores.platform` | Mean per-engine citation rate (0-100) |
| `trend` | Change against `--previous` |

Results vary by user, location, and day. Present them as a sample from given dates, compare only runs of the same panel, and do not call them rankings. Fewer than about 30 answers per engine is directional only; say so.

## 4. AI-referral traffic

```bash
python3 $S/geo_panel.py referrals ga4-sources.csv        # columns: Session source (or source/referrer) and Sessions
```

Returns AI sessions by engine, their share of all sessions, and a GA4 regex for a saved exploration or channel group. Many AI apps strip the referrer, so this is a floor.

## 5. Act on gaps

For each competitor gap: find the site page that should answer the prompt (`wp-keyword-research` map), score it with `wp-geo-citability`, and check the competitor's cited page for what it has (a direct answer, data, a comparison table, a fresher date). Off-site gaps (reviews, directories, Reddit, Wikipedia, YouTube) are recommendations for the user; the pack does not post anywhere.

## 6. Report

Collection dates, engines, answer count; the metrics table; per-engine table; competitor gaps; trend; missing pairs; label Observed. Pass the saved `geo-panel-*.json` to `geo_audit.py --measurement`.

## Rules

- No fabricated answers, citations, or results; missing data stays missing.
- No automated querying of services whose terms forbid it; no scraping.
- Keep answer excerpts short (under 300 characters) and do not store personal data from answers.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/evaluate/rank-tracker` and `seo-geo/evaluate/offsite-signal-analyzer` (commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0) and zubair-trabzada/geo-seo-claude `geo-brand-mentions`, `geo-compare`, and `geo-platform-optimizer` (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten as a site-agnostic measurement workflow; kept brand-authority scoring, per-platform coverage, AI-response tracking over time, and the AI-referral part of off-site analysis; replaced third-party scanning with a fixed prompt panel, a manual or connector collection protocol, CSV import, share-of-citation and competitor-gap metrics, query fan-out prompts, and scores that feed `wp-geo-audit`; dropped backlink analysis.
