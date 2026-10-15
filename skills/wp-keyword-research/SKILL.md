---
name: wp-keyword-research
description: >
  Turns a keyword list or Search Console export into a WordPress content plan: clusters keywords by meaning and
  intent, maps each cluster to the existing post, page, WooCommerce product, product category, or term that should
  rank for it, and finds gaps (no page targets the cluster), intent mismatches (buying keywords on blog posts),
  cannibalization (several URLs splitting the same query, a product competing with its category), and striking-distance
  queries (positions 8 to 20). Never invents search volumes. Use when the user asks for "keyword research for my
  WordPress site", "which page should target this keyword", "keyword mapping", "am I cannibalizing", "content gaps",
  or "quick wins from Search Console".
license: Apache-2.0
---

# wp-keyword-research

Keyword research tied to the site's real inventory. The output says which existing URL owns each cluster, what to create, and what to merge. Volumes, difficulty, and positions come only from files the user supplies.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Inputs

| Input | Source | Without it |
|---|---|---|
| Crawl snapshot | `crawl.py` (with `--wp` for focus keywords and object types) | Required |
| Keyword list | CSV from any tool: a `keyword` column, optional `volume`, `difficulty`, `intent`; or one keyword per line | Clusters come only from Search Console queries |
| Search Console export | Queries + Pages export (query, page, clicks, impressions, CTR, position). Header names are matched loosely | No cannibalization from data, no striking distance; say "not measured" |
| Seed topics | The user's description of what they sell or write about | Use the site's own titles and categories |

If the user has neither file, offer seed ideas from the site's categories, product categories, and top titles, label them **Estimated**, and recommend exporting Search Console data before acting.

## 2. Run

```bash
S=../wp-detect/scripts
python3 $S/crawl.py https://example.com --wp "wp --path=/srv/site" --limit 500
python3 $S/keyword_map.py .wp-seo-geo/crawl-<host>-<time>.json --keywords keywords.csv --gsc gsc-queries-pages.csv --min-impressions 20
```

`keyword_map.py` prints `mapping` (cluster, keywords, volume, intent, mapped URL, basis, alternatives) and `findings`.

- **Mapping basis:** `search-console` (the URL that already earns the most clicks and impressions for the cluster) beats `on-page match` (title, H1, slug, and focus keyword overlap of 0.45 or more).
- **Intent:** taken from the keyword file when present, else a pattern guess (buy, price, best, vs, how, what). Buying and non-buying keywords are never clustered together.
- WooCommerce: product categories are the default target for broad buying keywords, products for model-specific ones, posts for informational queries that link to both.

## 3. Interpret

| Code | Meaning | Recommendation |
|---|---|---|
| `gap` (review) | No page targets the cluster | Create the suggested type (post, page, product category). Confirm the cluster matters (volume or impressions) before recommending |
| `intent-mismatch` | Transactional cluster mapped to a blog post, or informational to a product | Point the cluster at a product category or service page; keep the post as support with a link |
| `cannibalization-gsc` (high) | Two or more URLs each take at least 10% of a query's impressions | Pick one URL. Merge the weaker page (redirect after merging), or differentiate titles and H1s and link the weaker page to the winner |
| `cannibalization-onsite` | Two pages share a focus keyword or near-identical titles | Same; check Search Console before calling it a problem |
| `cannibalization-product-category` | A product and its category target the same phrase | The category takes the broad term; the product title adds model or attribute |
| `striking-distance` (review) | Query at position 8 to 20 with impressions | Add the query to the title, H1, or a subheading; add a section that answers it; link to the page with the query as anchor (`wp-internal-links`) |

Merging content and adding redirects are recommendations here. Content work goes to `wp-content-refresh`, titles to `wp-meta-optimizer`, links to `wp-internal-links`, new products and categories to the user.

## 4. Report

1. Stack line and inputs used (files, row counts, date range if known).
2. Summary: the clusters with the most measured demand, the worst cannibalization, the top striking-distance wins.
3. Keyword map table: cluster, keywords, volume (or "not measured"), intent, target URL and type, basis, action (keep, retarget, create, merge).
4. Findings by code, worst first.
5. Not checked: missing inputs. Never fill volume, difficulty, or position with guesses.

Save as `.wp-seo-geo/wp-keyword-research-<host>-<time>.md`, and keep the keyword file name so a later run can be compared.

## Rules

- No invented metrics. Estimated items are labelled as such and never ranked by imagined volume.
- Respect the one-URL-per-cluster rule when recommending new content; do not propose a new page for a cluster an existing URL already ranks for.
- Never recommend deleting a page. Merging is a content change plus a redirect, done by the user or the suite's redirect module after approval.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/survey/keyword-research/SKILL.md` and `seo-geo/survey/serp-analysis/SKILL.md` (commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0), and nowork-studio/notfair-plugin `keyword-research` and `content-planner` (MIT, Copyright (c) 2026 Toprank Contributors). Changes: rewritten for WordPress; kept intent classification, clustering, prioritization from supplied data, striking-distance logic, and the no-invented-metrics rule; removed keyword tool and SERP connectors; added mapping to existing posts, pages, products, product categories, and terms, product-versus-category cannibalization, and Search Console-based cannibalization.
