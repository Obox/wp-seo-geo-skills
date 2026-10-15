---
name: wp-seo-drift
description: >
  Takes an SEO baseline of a WordPress site and later reports what changed: robots.txt rules, sitemap source and
  URL set, indexing settings, and per-page status, redirects, robots meta, canonical, title, meta description, H1,
  JSON-LD types, word count, sitemap membership, and stored SEO suite values. Flags dangerous changes first (a new
  noindex, a Disallow: /, a page that started returning 404, a canonical pointing elsewhere). Use before and after a
  plugin or theme update, an SEO plugin switch, a redesign, a migration, or a staging push, or when the user asks
  "what changed on my site", "did the update break SEO", "take an SEO snapshot", or "compare before and after".
license: MIT
---

# wp-seo-drift

A baseline is a crawl snapshot. A check recrawls the same URLs and diffs them. Read-only.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect

Run `wp-detect` and keep the fingerprint with the baseline: a changed stack line (suite, theme, builder, versions) explains most drift. With WP-CLI access, use `--wp` so stored suite values and settings are part of the baseline.

## 2. Baseline and check

```bash
S=../wp-detect/scripts
python3 $S/drift.py baseline https://example.com --wp "wp --path=/srv/site" --limit 200
#   -> .wp-seo-geo/baseline-<host>-<time>.json
# ... update, deploy, switch plugins ...
python3 $S/drift.py check .wp-seo-geo/baseline-<host>-<time>.json --wp "wp --path=/srv/site"
#   -> .wp-seo-geo/check-<host>-<time>.json and the diff
python3 $S/drift.py compare OLD.json NEW.json        # any two snapshots, including crawl.py output
```

- Use the same access level for both runs; a baseline without `--wp` compared with a check with `--wp` reports stored values as new, not changed.
- Staging to production: take the baseline on production, push, check production. Comparing a staging host with a production host reports every URL as changed.
- `--limit` should cover the money pages. The sitemap order decides which URLs are sampled; pass a fixed list through `crawl.py --urls` when it matters.

## 3. Interpret

| Code | Severity | Meaning |
|---|---|---|
| `robots-changed` | critical when `Disallow: /` was added, high for any other new `Disallow`, else medium | robots.txt text changed |
| `setting-changed` | critical when `blog_public` turned off; high for permalinks; else medium | Discourage search engines, permalinks, front page, attachment pages, physical robots.txt or llms.txt appearing |
| `sitemap-source-changed`, `sitemap-removed` | high | A suite switch, a suite's sitemap turned off, core taking over, or URLs dropped from the sitemap |
| `sitemap-added` | info | URLs added to the sitemap |
| `status` | critical when a working page now errors, else medium | A 4xx or 5xx collapses the per-page cascade (no separate title or H1 changes reported) |
| `redirect` | high | The page now redirects elsewhere |
| `robots` | critical when noindex added, high when removed | Page-level robots meta or `X-Robots-Tag` |
| `canonical` | high | Canonical changed or disappeared (skipped when the page also became noindex) |
| `title`, `h1` | medium | Text changed |
| `description` | medium when removed, low when changed | |
| `schema` | high when Product, Organization, Article, or BreadcrumbList disappeared, else low | JSON-LD types added or removed (for example Product gone after a suite switch) |
| `words` | medium when content shrank by more than 30% | Builder rendering failure, accidental revision |
| `sitemap` | high | Page dropped out of the sitemap |
| `stored` (`--wp`) | low | A stored suite value changed while the rendered title and description did not (template, import, migration) |

Expected changes (an intentional retitle, a page the user deleted) are listed separately once the user confirms them.

## 4. Report

1. Both stack lines (baseline and now) and the time between runs.
2. Critical and high changes first, each with before and after values and the likely cause (an update in the stack line, a suite switch, a setting).
3. Medium and low changes grouped by code, with counts.
4. Not checked: URLs that failed in either run, inputs missing from the baseline.
5. Next steps: `wp-migration-check` after a suite switch, `wp-meta-optimizer` or `wp-schema` for the owners of changed output.

Keep baselines under `.wp-seo-geo/`. They contain only public page data and stored SEO values, never credentials.

## Rules

- Read-only. Reverting a change goes through the owning skill's dry-run cycle.
- A drift report is evidence, not blame: a template change and a per-page edit look the same unless `stored` is available.

## License and attribution

MIT. Adapted from nowork-studio/notfair-plugin `seo-drift` (MIT, Copyright (c) 2026 Toprank Contributors) and zubair-trabzada/geo-seo-claude `geo-compare` (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten for WordPress; the baseline adds stored SEO suite values, core settings, sitemap source and membership, and robots.txt; cascades after errors and noindex are collapsed; severities follow the pack's output rules.
