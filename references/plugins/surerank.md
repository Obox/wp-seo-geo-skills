# SureRank adapter

Implements [contract.md](contract.md). Tested: SureRank 1.10.2 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 2, 3, 10, 11.

SureRank is Brainstorm Force's suite and is common next to Astra.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `surerank/surerank.php`, constant `SURERANK_VERSION` | Confirmed |
| Pro | `surerank-pro` | Docs-only |
| Public signature | `<!-- SureRank Meta Data -->`, body class `surerank-<version>`, `id="surerank-schema"`, REST namespace `surerank/v1` | Confirmed |

## Read and write map

SureRank groups per-object settings into a few meta keys (post meta and term meta use the same names):

| Field | Storage | Values |
|---|---|---|
| title | `surerank_settings_general[page_title]` | Text, `%variables%` allowed |
| description | `surerank_settings_general[page_description]` | Text |
| canonical | `surerank_settings_general[canonical_url]` | URL |
| noindex | `surerank_settings_post_no_index` | `yes` noindex, `no` index, absent = default |
| nofollow | `surerank_settings_post_no_follow` | `yes` |
| noarchive | `surerank_settings_post_no_archive` | `yes` |
| social | `surerank_settings_social` (array) | Not written by `seo_meta.php` |

**Write through the API, not raw meta.** Keys written directly inside the grouped array are ignored (Confirmed). Use `\SureRank\Inc\API\Post::update_post_meta_common( $id, $data )` or `\SureRank\Inc\API\Term::update_term_meta_common( $id, $data )`, with `$data` keyed by option name (`page_title`, `page_description`, `canonical_url`, `post_no_index`, `post_no_follow`). Confirmed: title and noindex rendered after an API write.

When a field is cleared, the API stores the global template text (for example `%title% - %site_name%`) instead of removing it. `seo_meta.php` removes the cleared key afterwards so the template stays live. Values that look like templates in a stored row are SureRank's own backfill, not user overrides.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | `surerank/v1/post/seo-settings` (auth) | Same route (auth). Payload Docs-only |
| URL | Rendered tags | None |

## Templates

Option `surerank_settings` (constant `SURERANK_SETTINGS`). **Absent until the settings screen is saved**; SureRank then uses built-in defaults. Confirmed defaults: page title `%title% - %site_name%`, term title `%term_title% - %site_name%`. Variables include `%title%`, `%site_name%`, `%tagline%`, `%content%`, `%term_title%`.

## Schema

- Free output in `script#surerank-schema`. Confirmed.
- Filters `surerank_set_schema`, `surerank_schema_type_data`. Confirmed in source.
- **WooCommerce: SureRank removes WooCommerce's Product block and emits no Product schema** (Confirmed). Product owner: `none`; `wp-detect` raises `no-product-schema`. Pro adds Product schema (Docs-only). Do not add a second Product block to "fix" it without the user deciding who should own Product.

## Sitemap

`/sitemap_index.xml`. Setting `enable_xml_sitemap` inside `surerank_settings`; core `wp-sitemap.xml` is off while it is on. Confirmed.

## robots.txt

Setting `robots_txt_content`, REST `surerank/v1/robots-txt` (virtual). Confirmed. Option `surerank_robots_txt_content` (Confirmed in code). Write with `suite_settings.php robots b64:<full text>`.

## llms.txt

No llms.txt generator. Draft with `llmstxt.py --generate` and hand it over.

## Redirects

None. No module, no route (Confirmed). The redirect owner is a standalone plugin or nothing.

## Free versus paid

Pro (Docs-only): Product and other advanced schema types, more sitemap types. Skip unless `surerank-pro` is active.

## Defaults that surprise

- Empty archives are noindexed (Confirmed).
- No Product schema on shops (see above).

## Never

- Write keys inside `surerank_settings_general` directly.
- Create `surerank_settings` from scratch; it changes every default at once.
