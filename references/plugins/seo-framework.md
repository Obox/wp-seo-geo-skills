# The SEO Framework adapter

Implements [contract.md](contract.md). Tested: The SEO Framework 5.2.0 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 2, 3, 10, 11.

TSF generates titles and descriptions automatically and offers a small set of per-object overrides. There are no title templates to edit.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `autodescription/autodescription.php`, constant `THE_SEO_FRAMEWORK_VERSION` | Confirmed |
| Paid extensions | `the-seo-framework-extension-manager` | Docs-only |
| Public signature | `<!-- The SEO Framework by Sybre Waaijer -->`, plain JSON-LD script tag, no REST namespace | Confirmed |

## Read and write map

Posts, pages, and products (post meta):

| Field | Key | Values |
|---|---|---|
| title | `_genesis_title` | Text. ` - Site title` is appended unless the post's "remove site title" box or the global setting removes it |
| description | `_genesis_description` | Text |
| canonical | `_genesis_canonical_uri` | URL |
| noindex | `_genesis_noindex` | `1` noindex, `-1` force index, `0` or empty = default |
| nofollow | `_genesis_nofollow` | Same three-state values |
| noarchive | `_genesis_noarchive` | Same |
| social | `_open_graph_title`, `_open_graph_description`, `_twitter_title`, `_twitter_description`, `_social_image_url`, `_social_image_id` | Not written by `seo_meta.php` |
| redirect | `redirect` (no underscore) | URL |

Terms: one array in term meta `autodescription-term-settings` with keys `doctitle`, `description`, `canonical`, `noindex`, `nofollow`, `noarchive` (same three-state robots values).

Direct writes are honored (Confirmed). The Genesis-era key names are intentional; TSF reads Genesis meta so sites can switch without losing data.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | None | None |
| URL | Rendered tags | None |

## Templates

None. Settings in option `autodescription-site-settings`: `title_separator` (default hyphen), `title_location` (default `right`), robots defaults per archive type (date, search, attachment, and post-format archives noindexed by default), and sitemap settings (`sitemaps_output`). Product and product category titles are generated the same way as posts and terms.

A "missing title" on TSF usually means "auto-generated title the user does not like". The fix is a per-object override, not a template.

## Schema

- Free output: WebSite, WebPage, and BreadcrumbList in a plain script tag. Confirmed.
- Filters `the_seo_framework_schema_graph_data`, `the_seo_framework_schema_entity_builders`, `the_seo_framework_schema_queued_graph_data`. Confirmed in source.
- WooCommerce: TSF's graph plus WooCommerce's Product block, so two BreadcrumbLists. Product owner: `woocommerce`. Confirmed.

## Sitemap

`/sitemap.xml`, a single flat urlset (no index). Controlled by `sitemaps_output` in `autodescription-site-settings`; core `wp-sitemap.xml` is off while it is on. Cached in transients; clear them (or wait for regeneration) before re-reading after a change. Confirmed.

## robots.txt

No editor. TSF adds its lines through WordPress's `robots_txt` filter. Changes need a filter in a site plugin or child theme, or a physical file the user creates. Skills hand over the lines; they do not create the file.

## llms.txt

No llms.txt generator. Draft with `llmstxt.py --generate` and hand it over.

## Redirects

Per-post `redirect` meta (free, Confirmed). No redirect manager.

## Free versus paid

Extension Manager (Docs-only): local business schema, articles schema extras, focus keyword analysis, and more. Skip unless the extension manager is active and the extension is enabled.

## Defaults that surprise

- Titles rendered with ` - Site title` even when the override did not include it (Confirmed).
- Noindexed pages keep their canonical (Confirmed). Not a bug.
- Empty archives are noindexed (Confirmed).
- Robots meta is printed without spaces (`noindex,max-snippet:-1,…`). Parse directives, not strings.

## Never

- Propose template edits; TSF has none.
- Rename `_genesis_*` keys.
