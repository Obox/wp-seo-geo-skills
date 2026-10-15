---
name: wp-geo-audit
description: >
  Scores how ready a WordPress site is to be fetched, understood, and cited by AI answer engines (ChatGPT search,
  Perplexity, Google AI Overviews and AI Mode, Gemini, Copilot, Claude) and lists the fixes worth the most points.
  Combines AI crawler access, server-rendered text, sitemap and llms.txt, structured data (Organization, Article,
  Product, BreadcrumbList, sameAs), E-E-A-T structure (About and Contact pages, author bylines, dates, sources), and
  passage citability over a sitemap sample, on the upstream weighted model. Brand and platform visibility are scored only
  from observed answer-engine results. Read-only. Use when the user asks for a "GEO audit", "AI search readiness", "why
  doesn't ChatGPT mention us", "optimize for AI Overviews", or "generative engine optimization report".
license: MIT
---

# wp-geo-audit

A readiness score from public HTML and the pack's heuristics. It does not observe citations; `wp-geo-measurement` does. The report must say which categories were measured and which were not, and never fill a gap with a guess.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

Run `wp-detect`. Load `shared/safety.md` and `shared/output.md`. The fingerprint names the SEO suite (which owns robots.txt, schema, and llms.txt), the Product-schema owner on shops, the builder, and the theme; every fix below is routed to one of those owners.

## 2. Run

```bash
S=../wp-detect/scripts
python3 $S/geo_audit.py https://example.com --wp "wp --path=/srv/site" --sample 10
python3 $S/geo_audit.py https://example.com --measurement .wp-seo-geo/geo-panel-example.com-<time>.json   # with observed data
```

It runs `ai_crawlers.py`, `llmstxt.py`, and `citability.py` and samples pages across child sitemaps (home always included). Add `--no-ua-probe` when the user does not want requests sent with crawler user agents. Saved to `.wp-seo-geo/geo-audit-<host>-<time>.json`.

## 3. The model

| Category | Weight | Measured from | Not measured when |
|---|---|---|---|
| Citability | 25 | Passage scores of sampled posts, pages, and products (`wp-geo-citability`) | No scoreable text (JavaScript-only pages) |
| Brand | 20 | Unbranded mention rate and share of citation from a prompt panel | No `--measurement` file |
| E-E-A-T | 20 | About, Contact, privacy pages; author bylines and dates on articles; outbound sources; author archives | Never (structural signals only) |
| Technical | 15 | AI search crawler access (35), Googlebot and Bingbot access (25), 150+ words in served HTML (20), sitemap (10), llms.txt (10) | robots.txt and pages unreachable |
| Schema | 10 | Organization or Person and WebSite on home, sameAs, Article on posts, Product on products, BreadcrumbList | Never |
| Platform | 10 | Per-engine citation rate from the panel | No `--measurement` file |

`score` is renormalized over measured categories (`measured_weight` of 100). Grades: A 80+, B 65+, C 50+, D 35+, F below. `priorities` ranks categories by points available (weight times gap): start there.

## 4. Interpret

| Code | Meaning | Route to |
|---|---|---|
| `engine-blocked` | Googlebot or Bingbot blocked: no AI Overviews, AI Mode, or Copilot grounding | `wp-sitemap-robots`, critical |
| `ai-search-blocked`, `ua-blocked`, `cloudflare-managed-robots` | AI search crawlers blocked by robots.txt, a firewall, or Cloudflare | `wp-ai-crawlers` |
| `geo-thin-html` | Under 150 words in the served HTML: thin, or rendered by JavaScript that AI crawlers do not execute | Builder (lazy-loaded tabs, sliders, JS widgets) or content; `wp-seo-page` |
| `citability-low`, `passage-weak`, `product-no-faq`, `product-no-specs` | Passages that do not answer, are not self-contained, or lack data | `wp-geo-citability` |
| `geo-no-entity`, `geo-no-sameas` | No Organization or Person entity, or no sameAs to official profiles | `wp-schema` through the SEO suite's knowledge graph settings |
| `geo-no-about`, `geo-no-author` | No About page, or articles without a visible or structured author | Content and theme (author box), `wp-schema` (Article author) |
| `llms-*` | llms.txt missing, broken, or listing noindex pages | `wp-llmstxt` (optional; low priority unless broken) |

Shops: product pages are scored with their spec, FAQ, and comparison passages separately from the short description; Product schema ownership comes from `wp-ecommerce-seo`.

## 5. Report

Use `shared/output.md`. Lead with the score, the grade, and `measured_weight` ("72 of 100 weight measured; brand and platform not measured"). Then the category table, the top five fixes with owner and expected category, the evidence per finding, and Not checked. Label everything Estimated except panel data (Observed, with collection dates). Offer `wp-geo-measurement` when brand and platform are missing.

Compare runs with `wp-seo-drift` or by keeping the saved JSON: same sample size and `--measurement` panel, or the scores are not comparable.

## Rules

- Read-only. Fixes run in the routed skill, under its write cycle.
- Never estimate brand or platform visibility from on-site signals.
- Do not promise rankings, citations, or traffic. llms.txt is optional: no major engine documents using it for ranking.

## License and attribution

MIT. Adapted from zubair-trabzada/geo-seo-claude `geo-audit` and `geo-report` (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten for WordPress; kept the six weighted categories and the report structure; replaced parallel subagents with sequential scripts; scored only measured categories with renormalized weights and moved brand and platform to observed panel data; added WordPress technical weights (crawler access through the suite's robots editor, server-rendered builder output, suite sitemap, llms.txt ownership), per-owner routing, and WooCommerce product passages.
