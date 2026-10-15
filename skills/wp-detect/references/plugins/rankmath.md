# Rank Math adapter

Implements [contract.md](contract.md). Tested: Rank Math 1.0.280 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 2, 3, 10, 11, 12.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `seo-by-rank-math/rank-math.php`, constant `RANK_MATH_VERSION` | Confirmed |
| Pro | `seo-by-rank-math-pro` | Docs-only |
| Public signature | `<!-- Search Engine Optimization by Rank Math - https://rankmath.com/ -->`, `class="rank-math-schema"`, REST namespace `rankmath/v1` | Confirmed |
| Not configured | Until the setup wizard is completed or skipped, Rank Math prints no frontend output (`\RankMath\Helper::is_invalid_registration()`). `wp-detect` reports `seo-suite-not-configured` | Confirmed |

## Modules

Option `rank_math_modules` is the list of enabled modules. Stored default on the probe: `link-counter`, `analytics`, `seo-analysis`, `sitemap`, `rich-snippet`, `woocommerce`, `buddypress`, `bbpress`, `acf`, `web-stories`, `content-ai`, `instant-indexing`, `ai-visibility`. `redirections` is free but **off by default**. Read module state with `\RankMath\Helper::is_module_active( '<module>' )`. Never toggle a module unless the user asks.

## Read and write map

Same keys on post meta and term meta:

| Field | Key | Values |
|---|---|---|
| title | `rank_math_title` | Text, `%variables%` allowed |
| description | `rank_math_description` | Text |
| canonical | `rank_math_canonical_url` | URL |
| robots | `rank_math_robots` | Array of directives: `index` or `noindex`, `nofollow`, `noarchive`, `noimageindex`, `nosnippet`. Absent = template default |
| advanced robots | `rank_math_advanced_robots` | Array (`max-snippet`, …) |
| focus keyword | `rank_math_focus_keyword` | Comma list; the first is primary |
| social | `rank_math_facebook_*`, `rank_math_twitter_*` | Registered (Confirmed); not written by `seo_meta.php` |

Direct `update_post_meta` / `update_term_meta` is honored with no extra step (Confirmed). `seo_meta.php` keeps any extra directives already in `rank_math_robots` and only toggles `index`/`noindex` and `nofollow`.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | No `wp/v2` meta. `rankmath/v1/getHead` exists only when Headless CMS Support is enabled | `POST rankmath/v1/updateMeta` (auth; route Confirmed, payload Docs-only: `objectType`, `objectID`, `meta`) |
| URL | Rendered tags | None |

## Templates

Option `rank-math-options-titles`. Confirmed keys: `pt_<post_type>_title`, `pt_<post_type>_description` (default `%excerpt%`), `pt_<post_type>_robots`, `pt_<post_type>_default_rich_snippet` (product default `product`), `tax_<taxonomy>_title` (default `%term% %sep% %sitename%`), `tax_<taxonomy>_description` (default `%term_description%`), `title_separator`, `noindex_empty_taxonomies` (default `on`). No `tax_product_cat_*` keys are stored until settings are saved; Rank Math then falls back to its defaults.

Variables: `%title%`, `%sep%`, `%sitename%`, `%page%`, `%excerpt%`, `%term%`, `%term_description%`, `%category%`, `%focuskw%`. Product variables `%wc_price%`, `%wc_sku%` and others are registered by the WooCommerce module (`modules/woocommerce/class-wc-vars.php`) and only resolve while it is on. Confirmed in source.

## Schema

- Free output: one `@graph` in `script.rank-math-schema`. Confirmed.
- Extend with the `rank_math/json_ld` filter (receives the graph array and the JSON-LD object). Confirmed.
- WooCommerce module on (default): Rank Math **replaces** WooCommerce's Product block with its own Product. Product owner: `rankmath`. Confirmed. With the module off, WooCommerce core is the owner.
- Per-post schema is stored in `rank_math_schema_*` post meta. Skills do not write it in v1; they extend through the filter.

## Sitemap

`/sitemap_index.xml`. `/sitemap.xml` returns **404** (Confirmed): a sitemap check that only tries `/sitemap.xml` will report "no sitemap" wrongly. Core `wp-sitemap.xml` is off while the `sitemap` module is on.

- Options `rank-math-options-sitemap`: `pt_product_sitemap` = `on`; `product_cat` sitemap off by default (`tax_product_cat_sitemap` unset). Confirmed.
- Cache: files in `wp-content/uploads/rank-math/`. Clear with `\RankMath\Sitemap\Cache::invalidate_storage()` before re-reading (`seo_meta.php` calls it after a robots change). Do not delete the files by hand.

## robots.txt

Editor stored in `rank-math-options-general[robots_txt_content]`; output stays virtual. Confirmed. If a physical `robots.txt` exists, the editor is ignored and Rank Math says so in its UI. Write with `suite_settings.php robots b64:<full text>` (dry run, then `apply`; prints the rollback). The editor content replaces the whole virtual file, including WooCommerce's lines.

## llms.txt

Module `llms-txt` in `rank_math_modules`; served virtually through the rewrite `^llms\.txt$` with `X-Robots-Tag: noindex, nofollow` (Confirmed). Settings in `rank-math-options-general`: `llms_post_types`, `llms_taxonomies`, `llms_limit` (default 50), `llms_extra_content`. Lists only posts that pass Rank Math's own indexable check, so a per-post noindex removes a page. Prints a "Generated by Rank Math" line before the H1. Filters: `rank_math/llms_txt/posts_query_args`, `/posts`, `/terms`, `/extra_content`, `/post_description`. Toggle with `suite_settings.php llms on|off` (calls `Helper::update_modules` and clears rewrite rules, as Rank Math's own module switch does; Confirmed). A physical `llms.txt` shadows the virtual one.

## Redirects

Free Redirections module, off by default. Table `wp_rank_math_redirections`, REST `rankmath/v1/updateRedirection`. Confirmed route. Enabling the module is a settings change.

## Free versus paid

Pro (Docs-only): advanced WooCommerce schema fields (GTIN, brand from attributes), news and video sitemaps, multiple schema per post, Google Analytics integration depth. Skip unless `seo-by-rank-math-pro` is active.

## Defaults that surprise

- Empty taxonomy archives are noindexed (`noindex_empty_taxonomies`).
- Noindexed pages print no canonical (Confirmed).
- Robots meta prints `follow, noindex` (Rank Math's order). Parse directives, not strings.

## Never

- Enable or disable modules as a side effect.
- Report "no SEO output" while Rank Math is not configured; report the not-configured state.
- Write `rank_math_schema_*` meta in v1.
