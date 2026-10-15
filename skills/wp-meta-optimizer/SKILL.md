---
name: wp-meta-optimizer
description: >
  Writes and fixes WordPress SEO titles and meta descriptions in the active SEO suite's own fields (Yoast SEO, Rank
  Math, AIOSEO, SiteSEO, SureRank, SEOPress, The SEO Framework, Slim SEO) or its title templates: finds missing,
  truncated, duplicate, and double-printed titles and descriptions across the site, tells stored values from template
  output, flags low click-through pages from a Search Console export, drafts options with character and pixel counts,
  and applies approved changes with read-back and rollback. Covers posts, pages, WooCommerce products, product
  categories, and other terms. Use when the user asks to "fix my meta descriptions", "write SEO titles", "my titles are
  cut off in Google", "duplicate titles", "improve CTR", or "change the title template".
license: Apache-2.0
---

# wp-meta-optimizer

Titles and descriptions are owned by one SEO suite. This skill finds what is wrong, decides whether the fix belongs in a per-page field or in the suite's template, drafts options, and writes only what the user approves.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

1. Run `wp-detect` (or reuse this session's fingerprint). Load `shared/safety.md`, `shared/output.md`, the suite adapter `plugins/<seo.adapter>.md` (its **Read and write map** and **Templates** sections), the theme adapter, and `plugins/woocommerce.md` when products are in scope.
2. `seo.adapter = generic` (unknown suite) or more than one suite active: report and stop before any write. `none`: WordPress prints `<title>` from core and no meta description; recommend choosing a suite rather than writing raw meta.
3. Rank Math `state = not-configured` prints nothing until its setup wizard runs. Say so before reporting "missing" descriptions.

## 2. Gather

```bash
S=../wp-detect/scripts
# Site-wide
python3 $S/crawl.py https://example.com --wp "wp --path=/srv/site" --limit 300
python3 $S/meta_audit.py .wp-seo-geo/crawl-<host>-<time>.json --csv .wp-seo-geo/meta-rows.csv
python3 $S/meta_audit.py SNAPSHOT --gsc search-console-pages.csv          # + low click-through candidates
# One page
python3 $S/page_check.py https://example.com/post/ --wp "wp --path=/srv/site"
wp eval-file $S/seo_meta.php get post 42,43        # stored values in the active suite
wp eval-file $S/seo_meta.php get term 17
```

Without WP-CLI, run `crawl.py` without `--wp`: findings still come from rendered output, but "stored or template" becomes not measured.

## 3. Decide where each fix belongs

| Finding (`meta_audit.py` code) | Usually means | Fix in |
|---|---|---|
| `title-missing`, `description-missing` on many pages of one type | Template for that post type or taxonomy is empty | Suite template (one settings change set, `shared/safety.md`) |
| `description-missing` on posts with no excerpt | Rank Math's default `%excerpt%` and similar templates have nothing to read | Per-page descriptions for important pages, or a better template |
| `title-long` with the site name appended | Template adds separator and site name to an already long title | Per-page title, or shorten the template suffix |
| `title-duplicate` across paginated or near-identical pages | Same template output for different content | Per-page titles; if two pages target the same query, it is cannibalization (`wp-keyword-research`) |
| `title-multiple`, `description-multiple` | Theme or second plugin prints its own tag. Hello Elementor prints a duplicate description on posts and products | Theme setting or filter from the theme adapter. Never write meta to work around it |
| `ctr-low` | Ranks on page one but is clicked far less than typical for the position | Per-page title and description aligned to the top queries |
| Stored value differs from rendered (`page_check.py`) | Cache, a template override, or a second system | Investigate; do not write again |

`sources` in the `meta_audit.py` output counts stored versus template values. A site where nearly every title is `template` is fixed faster in the template than with hundreds of per-page writes.

## 4. Draft

For each page in scope, give two or three options with counts:

- **Title:** 30 to 60 characters and under about 580 pixels (`page_check.py` and `meta_audit.py` report both). Primary topic near the front, one qualifier that matches intent (price, year, location, "guide", "for beginners"), brand last if the template does not already add it. Do not repeat the brand twice.
- **Description:** 70 to 160 characters. Say what the page gives the reader, in the words of its top queries when a Search Console export exists. Google may rewrite either one; accuracy beats keyword stuffing.
- **Products:** product name plus the one attribute buyers search for. Never put a price, stock state, or rating in stored meta: they go stale. Rank Math's `%wc_price%`-style variables resolve live and are allowed in templates only when its WooCommerce module is on (`plugins/rankmath.md`).
- **Product categories:** the category noun plus the qualifier shoppers use; descriptions say what the range covers.
- **Variables:** when writing a per-page value, write the final text or use the active suite's own variables from its adapter. Never paste another suite's variable syntax (`references/migration-map.md`).

Label metrics: lengths are Measured; CTR and position from an export are User-provided; the typical CTR curve in `meta_audit.py` is Estimated.

## 5. Apply (only after approval)

Follow `shared/safety.md`: preflight with backup or staging confirmation, dry-run table, approval by row, apply once, read back, rollback note. Batch caps: 25 posts or terms, 10 products or product categories, one template change set.

```bash
# Per-page fields, any of the eight suites (the script picks the suite's keys and write path). One row, dry run:
wp eval-file $S/seo_meta.php set post 42 title="Widget Cleaning Guide: Tools and Steps" description="..."
# Approved rows go into one change file and through the runner
cat > .wp-seo-geo/changes.json <<'JSON'
{"changes": [
  {"script": "seo_meta.php", "args": ["set", "post", "42", "title=Widget Cleaning Guide: Tools and Steps", "description=..."]},
  {"script": "seo_meta.php", "args": ["set", "term", "17", "description=..."]}
]}
JSON
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site"                 # preflight + dry run table
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply \
  --confirm "<the user's backup or staging statement, verbatim>"       # apply once, read back, rollback file
# Clearing a per-page field (template applies again) is setting it empty: "title="
```

`safe_write.py` (`shared/safety.md` section 0) runs preflight, refuses conflicts and over-cap batches, applies once, reads back, stops on the first mismatch, and saves the rollback file. Undo with `safe_write.py --rollback <file>`.

- Templates: show the option key, the current value, and the new value from the adapter's **Templates** section. Apply through the suite's settings screen, or `wp option patch update <option> <key> '<value>'` only when the adapter names that key as Confirmed. One change set per approval.
- Fields the free plan lacks (adapter **Free versus paid**) are not written.
- After the batch, clear the caches the adapter names, then re-run `page_check.py` (or recrawl the batch) and report each row as verified, stored but not rendered, or failed.

## 6. Report

`shared/output.md` shape. Group findings by fix location (template, per-page, theme), worst first, with counts. For writes, include the dry-run table and, after applying, the read-back table and rollback commands saved under `.wp-seo-geo/`.

## Rules

- One suite owns titles and descriptions. Never write meta into a second suite or into theme fields to "make it show".
- Never write descriptions with prices, stock, ratings, or dates that will go stale.
- Duplicate tags printed by the theme are a theme fix, not a content fix.
- No more than the batch cap per approval, even when the user says "do them all".

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/implement/serp-markup-builder/SKILL.md` (meta mode; commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0), and nowork-studio/notfair-plugin `meta-tags-optimizer` and `sxo` (MIT, Copyright (c) 2026 Toprank Contributors). Changes: rewritten for WordPress; kept the length targets, option drafting, intent-first wording, and Measured/User-provided/Estimated labels; removed CORE-EEAT checks, A/B testing, HTML tag templates, and connector calls; added template-versus-stored analysis per SEO suite, WooCommerce product and category rules, duplicate tag ownership by theme, a click-through check from a Search Console export, and guarded writes through `seo_meta.php`.
