---
name: wp-sitemap-robots
description: >
  Checks and fixes WordPress XML sitemaps and robots.txt. Finds who serves each (the SEO suite, WordPress core
  wp-sitemap.xml, a physical file, or a second plugin), robots rules that block the site, assets, or AI crawlers, a
  missing or wrong Sitemap line, sitemap index children that error, are empty, or are not listed, public post types and
  taxonomies (including WooCommerce products and product categories) missing from the sitemap, and sampled sitemap URLs
  that redirect, error, are noindex, or canonicalize elsewhere. Writes robots.txt rules only through the active SEO
  suite's editor, one reviewed change set at a time. Use when the user asks to "check my sitemap", "sitemap errors in
  Search Console", "is my robots.txt blocking Google", "wp-sitemap.xml and Yoast sitemap both exist", or "add my sitemap
  to robots.txt".
license: MIT
---

# wp-sitemap-robots

Sitemaps and robots.txt on WordPress are usually virtual: generated on request by the SEO suite or core. A physical file on disk silently overrides them. This skill finds the real source first, then checks content.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

Run `wp-detect`. Load `shared/safety.md`, `shared/output.md`, and the suite adapter (its **Sitemap** and **robots.txt** sections), plus `plugins/woocommerce.md` on shops. Conflict `physical-robots-txt` means the suite's robots editor is ignored.

## 2. Check

```bash
S=../wp-detect/scripts
python3 $S/sitemap_check.py https://example.com --wp "wp --path=/srv/site" --sample 10
```

Without `--wp`, physical files, public post types, and shop indexation by product state are Not checked; everything served over HTTP is still checked.

Output: `robots_txt` (origin, groups, AI crawler table), `sitemap` (index, generator, children with status, URL count, lastmod, listed or not), `sampled` URLs per child, `shop`, `findings`, `not_checked`.

## 3. Interpret

| Code | Meaning | Owner and fix |
|---|---|---|
| `blog-public-off` | **Settings → Reading → Discourage search engines** is on; core adds `Disallow: /` or noindex | WordPress setting. Critical on production; normal on staging |
| `robots-block-all` | `Disallow: /` for all or for Googlebot | Whoever serves the file (origin in the output) |
| `robots-blocks-assets` | `/wp-content/` or `/wp-includes/` blocked: Google cannot render pages | Remove the rule |
| `robots-physical` | A real `robots.txt` file exists | The file wins over every suite editor. The user decides to keep it (and edit it) or remove it so the suite's virtual file takes over |
| `robots-missing`, `robots-no-sitemap`, `robots-sitemap-host`, `robots-sitemap-mismatch` | No file, no `Sitemap:` line, a line pointing at another host, or at a sitemap that is not the one served | Suite robots editor (SiteSEO prints no `Sitemap:` line by design) |
| `x-robots-tag` | Sitemap served with a robots header | Server or security plugin |
| `sitemap-missing` | No sitemap at the suite's URL or `wp-sitemap.xml` | Suite sitemap setting (a suite with its sitemap off falls back to core) |
| `sitemap-duplicate-core` | Core `wp-sitemap.xml` still serves next to the suite's sitemap | Usually harmless if robots.txt and Search Console point to the suite's. Report; turning core off is the suite's job |
| `sitemap-child-error`, `sitemap-child-empty`, `sitemap-unlisted-child` | A child sitemap errors, is empty, or exists but is not in the index | Suite settings; flush the suite's sitemap cache (adapter) |
| `sitemap-type-missing`, `sitemap-tax-missing` | A public post type with published items, or category / product_cat, has no child sitemap | Suite per-type sitemap setting. Builder template types are excluded on purpose |
| `sitemap-url-error`, `sitemap-url-redirect`, `sitemap-noindex`, `sitemap-noncanonical` | Listed URLs that should not be listed | Suite: noindexed items should drop out of its sitemap; redirects mean stale slugs |
| `sitemap-lastmod` | lastmod missing or identical everywhere | Suite; low priority |
| `shop-indexation` | Cart, checkout, account in the sitemap or indexable; hidden or out-of-stock products listed | `wp-ecommerce-seo` |

Suite behaviours that look like bugs but are documented (TSF caches its sitemap in a transient; AIOSEO's index may not list page and product children; SEOPress lists noindexed WooCommerce pages) are in `verification-matrix.md` section 12 and `plugins/woocommerce.md`. Cite them rather than calling them errors.

AI crawler rules (GPTBot, ClaudeBot, PerplexityBot, Google-Extended, and others) are reported here and decided in `wp-ai-crawlers`.

## 4. Fix robots.txt (only when asked)

One change set per approval (`shared/safety.md`):

1. Preflight with backup or staging confirmation.
2. Dry run: the full current `robots.txt` as served, the full proposed text, and a diff.
3. Apply through the owner named in the adapter. For Rank Math, Slim SEO, SureRank, and AIOSEO, `suite_settings.php` does steps 2-5 in one guarded call:

   ```bash
   wp eval-file $S/suite_settings.php robots b64:<base64 of the full proposed robots.txt>          # dry run: before, after, diff
   printf '{"changes":[{"script":"suite_settings.php","args":["robots","b64:%s"]}]}' "$B64" > .wp-seo-geo/changes.json
   python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply --confirm "<backup or staging statement>"
   ```

   The runner re-reads the editor with `suite_settings.php get`, compares it with the proposal, and saves the rollback file.

   - Rank Math: `rank-math-options-general[robots_txt_content]` (Confirmed). The editor text replaces the whole virtual file.
   - Slim SEO: `slim_seo[robots_txt_editable]`, `[robots_txt_content]` (Confirmed).
   - SureRank: `surerank_robots_txt_content` (Confirmed).
   - AIOSEO: Allow and Disallow rules per user agent in `aioseo_options` `tools.robots` (Confirmed); AIOSEO merges them with the core output, and Sitemap lines come from AIOSEO itself.
   - Yoast: its file editor creates a **physical** file. Hand the user the lines and say so; do not create it.
   - TSF, SiteSEO, free SEOPress: no editor. Hand over the lines for a `robots_txt` filter in a child theme or must-use plugin the user creates.
   - Physical file present: the user edits the file. The pack never writes files in the web root.
4. Read back: fetch `/robots.txt` and diff against the approved text.
5. Rollback note: the previous full text.

Sitemap settings (include or exclude a post type or taxonomy) are suite options: same cycle, one change set, applied in the suite's settings screen, read back by fetching the sitemap index.

## 5. Report

Stack line; who serves robots.txt and the sitemap; findings worst first; the AI crawler table (allowed, blocked, not mentioned); Not checked; proposed change set if requested.

## Rules

- Never create, overwrite, or delete a physical `robots.txt` or sitemap file.
- Never edit `.htaccess` or server config; report server-level issues to the host.
- `Disallow` does not remove a page from the index; noindex does. Do not suggest robots rules to deindex pages.

## License and attribution

MIT. Adapted from nowork-studio/notfair-plugin `sitemap-audit` (MIT, Copyright (c) 2026 Toprank Contributors) and zubair-trabzada/geo-seo-claude `geo-crawlers` (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten for WordPress; added suite versus core sitemap detection, physical versus virtual robots.txt, per-suite robots editors, public post type and taxonomy coverage, WooCommerce page handling, and the change-set write cycle.
