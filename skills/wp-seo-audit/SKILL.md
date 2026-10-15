---
name: wp-seo-audit
description: >
  Full-site technical SEO audit for WordPress. Crawls the sitemap and a page sample, reads the site's settings
  through WP-CLI when available, and reports indexing switches (Discourage search engines, plain permalinks, home
  noindex), robots.txt rules, sitemap health and published content missing from it, status errors, canonicals, H1s,
  thin pages, image alt, duplicate titles, JSON-LD errors and duplicate schema owners, hreflang, broken and
  redirected internal links, HTTPS and host duplicates, search, author, date and attachment archives, security headers,
  and WooCommerce shop indexation. Every finding names the owner that fixes it on the detected stack (SEO suite,
  theme, builder, server, WordPress settings, WooCommerce). Use when the user asks for "an SEO audit of my WordPress
  site", "technical SEO check", "why is my site not indexed", or "site health for SEO". For one URL use wp-seo-page.
license: Apache-2.0
---

# wp-seo-audit

A read-only, site-wide technical audit that phrases every fix for the stack `wp-detect` found. It never writes. Fixes are handed to the skill that owns them.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

1. Run `wp-detect` (or reuse the session fingerprint). Load `shared/output.md`, `shared/access-levels.md`, the suite adapter, the theme adapter, and `plugins/woocommerce.md` if a shop is active.
2. Fingerprint conflicts go at the top of the report. `site_audit.py` repeats them under their fingerprint codes (`multiple-seo-suites`, `theme-seo-output`, `search-engines-discouraged`, and so on; table in `shared/fingerprint.md`) with `owner = see wp-detect`.
3. Ask for, but do not require: a Search Console export (pages and queries), and whether the site is production or staging. Missing inputs are listed under Not checked.

## 2. Crawl

```bash
S=../wp-detect/scripts
python3 $S/crawl.py https://example.com --wp "wp --path=/srv/site" --limit 300 --workers 2 --delay 0.3
python3 $S/site_audit.py .wp-seo-geo/crawl-<host>-<time>.json --wp "wp --path=/srv/site"
python3 $S/meta_audit.py .wp-seo-geo/crawl-<host>-<time>.json          # titles and descriptions in depth
python3 $S/sitemap_check.py https://example.com --wp "wp --path=/srv/site"   # sitemap and robots.txt in depth
```

- URL only: drop `--wp`. Settings, inventory, physical files, stored meta, and shop indexation by product type become Not checked; everything rendered still runs.
- Large sites: the crawl uses the sitemap plus published content missing from it (with `--wp`). Raise `--limit` in steps and keep `--workers` at 2 or 3 on shared hosting. Say how many URLs were crawled out of how many listed.
- Live probes (HTTPS, host, trailing slash, search, author, date, attachment, headers) send a handful of extra requests. Use `--no-probes` if the user forbids them.

## 3. Interpret

`site_audit.py` returns `findings` (severity, code, url, evidence, owner, fix), a `summary` count, and `not_checked`.

| Area | Codes | WordPress cause and owner |
|---|---|---|
| Indexing switches | `blog-public-off`, `home-noindex`, `plain-permalinks` | **Settings → Reading** "Discourage search engines" (often left on after launch from staging); suite home robots; **Settings → Permalinks**. Critical on production |
| robots.txt | `robots-block-all`, `robots-blocks-assets`, `robots-missing`, `robots-no-sitemap`, `robots-physical`, `ai-crawlers-blocked` | A physical `robots.txt` overrides the suite's editor. Edit through the suite (`wp-sitemap-robots`), not the file, unless the physical file is the chosen owner |
| Sitemap | `sitemap-missing`, `sitemap-child-error`, `sitemap-unlisted-child`, `sitemap-missing-urls`, `sitemap-noindex`, `sitemap-noncanonical`, `sitemap-url-error`, `sitemap-url-redirect` | Suite sitemap settings; core `wp-sitemap.xml` comes back when a suite's sitemap is off. Details in `wp-sitemap-robots` |
| Pages | `page-error`, `canonical-missing`, `canonical-multiple`, `canonical-broken`, `canonical-elsewhere`, `money-noindex`, `h1-missing`, `h1-multiple`, `thin-pages`, `image-alt`, `title-duplicate` | `h1-multiple` is usually the theme title plus a content H1 (`wp-seo-page` names the owner per page). Thin pages: tag archives, empty categories, attachment pages, builder pages with little text. `canonical-broken`: the canonical target errors, redirects, or is noindex (suites drop such pages from the sitemap, so the crawl finds them through the published inventory). `money-noindex`: a product, product category, the shop page, or the front page is noindex |
| Schema | `jsonld-invalid`, `schema-duplicate` | Two emitters (suite plus theme, suite plus WooCommerce, two plugins). `wp-schema` picks one owner |
| International | `hreflang-xdefault`, `hreflang-reciprocal` | Detection level only; WPML and Polylang depth is not in v1 |
| Links | `link-broken`, `link-redirect` | Content links to deleted or moved posts. `wp-internal-links` proposes replacements |
| Hosts and archives | `no-https-redirect`, `https-redirect-temporary`, `https-redirect-target`, `host-duplicate`, `trailing-slash`, `search-indexable`, `author-archive`, `author-enumeration`, `date-archive`, `attachment-pages` | Server or host for redirects; suite settings for archive noindex and attachment redirects; **Settings → Media** attachment pages on WordPress 6.4+ |
| Server | `security-headers`, `generator` | Host or a security plugin; theme or suite for the generator tag. Low priority for SEO |
| Shop | `shop-indexation` | Cart, checkout, and account pages indexable or in the sitemap; out-of-stock and hidden products; product categories missing from the sitemap. Depth in `wp-ecommerce-seo` |

Severity follows `shared/output.md`. Raise a finding when it hits money pages (home, top products, service pages); lower it on a staging host. Findings marked `review` need a human decision (for example, keep out-of-stock products indexed or not).

## 4. Report

1. Stack line, crawl scope (URLs crawled of URLs listed), access level.
2. Summary: the two to four findings that matter most, in plain words.
3. Findings grouped by owner, worst first, each with evidence (the URL and observed value) and the fix phrased for the active stack: for example "Rank Math → Titles & Meta → Misc Pages → Noindex search results", taken from the adapter, not from memory.
4. Conflicts.
5. Not checked: everything in `not_checked`, plus inputs not supplied (Search Console, Core Web Vitals, backlinks).
6. Next skills: the owning skill per group (`wp-meta-optimizer`, `wp-schema`, `wp-internal-links`, `wp-sitemap-robots`, `wp-ecommerce-seo`, `wp-content-refresh`).

Save the report as `.wp-seo-geo/wp-seo-audit-<host>-<time>.md`. The crawl snapshot doubles as a drift baseline (`wp-seo-drift`).

## Rules

- Read-only. Fixes go through the owning skill's dry-run and approval cycle.
- Missing data is not zero: a probe that failed or was skipped is Not checked, never a pass.
- Do not recommend turning off a suite module, WooCommerce structured data, or a theme feature unless that is the fix for a stated conflict, and say what else it changes.
- Core Web Vitals and PageSpeed are not measured by this pack. If the user supplies a report, quote it as User-provided.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/tune/technical-seo-checker/SKILL.md` (commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0), nowork-studio/notfair-plugin `seo-analysis`, `broken-link-checker`, and `hreflang-international` (MIT, Copyright (c) 2026 Toprank Contributors), and zubair-trabzada/geo-seo-claude `geo-technical` (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten for WordPress; kept the crawl, index, canonical, redirect, link, hreflang, and header checks; removed scoring, Search Console and PageSpeed connectors, and memory files; added WordPress settings, permalink, archive, attachment, physical-file, suite-versus-core sitemap, schema-owner, and WooCommerce indexation checks with stack-specific owners.
