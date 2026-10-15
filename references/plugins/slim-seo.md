# Slim SEO adapter

Implements [contract.md](contract.md). Tested: Slim SEO 4.11.3 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 3, 10, 11, 12.

Slim SEO generates meta and schema automatically. Per-object overrides live in one array, so a write changes only the keys it sets and the automation fills the rest.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `slim-seo/slim-seo.php`, constant `SLIM_SEO_VER` | Confirmed |
| Pro | `slim-seo-pro` | Docs-only |
| Public signature | No HTML comment. `id="slim-seo-schema"`. REST namespaces `slim-seo`, `slim-seo-redirection`. Sitemap stylesheet under `/wp-content/plugins/slim-seo/` | Confirmed |

## Read and write map

Post meta and term meta `slim_seo` (array):

| Field | Key | Values |
|---|---|---|
| title | `slim_seo[title]` | Text. Absent = generated |
| description | `slim_seo[description]` | Text |
| canonical | `slim_seo[canonical]` | URL |
| noindex | `slim_seo[noindex]` | `1` = noindex. Absent = default. No nofollow or "force index" field |
| social | `slim_seo[facebook_image]`, `slim_seo[twitter_image]` and similar | Not written by `seo_meta.php` |

No focus keyword field. Direct writes are honored (Confirmed). `seo_meta.php` removes a key when it is cleared and deletes the meta when the array becomes empty.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | `slim_seo` meta on posts and pages, registered only during `rest_api_init` (auth) | `POST /wp/v2/posts/<id>` with `meta.slim_seo` (auth; Docs-only). Products and terms: no REST write |
| URL | Rendered tags | None |

## Templates

Option `slim_seo`; an empty option means all defaults (Confirmed). Templates are read with `Option::get( "{$post_type}.title" )`. Defaults: post title `{{ post.title }} {{ sep }} {{ page }} {{ sep }} {{ site.title }}`, term title `{{ term.name }} …`. Filters `slim_seo_meta_title`, `slim_seo_meta_description`.

Feature switches live in `slim_seo[features]`: `meta_title`, `meta_description`, `meta_robots`, `open_graph`, `twitter_cards`, `canonical_url`, `rel_links`, `sitemaps`, `images_alt`, `breadcrumbs`, `feed`, `schema`, `redirection`, `no_category_base` (all on by default). Confirmed in source.

## Schema

- Free output: one graph in `script#slim-seo-schema`. Confirmed.
- Extend with `slim_seo_schema_graph`. Confirmed in source.
- WooCommerce: Slim SEO's graph with its own BreadcrumbList, plus WooCommerce's Product block, so two BreadcrumbLists. Product owner: `woocommerce`. Confirmed.

## Sitemap

`/sitemap.xml` index with `sitemap-post-type-*.xml` children. Controlled by the `sitemaps` feature; core `wp-sitemap.xml` is off while it is on. **Hidden catalog products are excluded** (the only suite that does this; Confirmed).

## robots.txt

Slim SEO adds search-result disallows to the virtual file. Optional editor in the `slim_seo` option: `robots_txt_editable`, `robots_txt_content`. Confirmed. Write with `suite_settings.php robots b64:<full text>`.

## llms.txt

No llms.txt generator. Draft with `llmstxt.py --generate` and hand it over.

## Redirects

Free redirection module (`redirection` feature, REST namespace `slim-seo-redirection`). Confirmed.

## Free versus paid

Slim SEO Pro (Docs-only): schema builder, link manager, content analysis. Skip unless Pro is active.

## Defaults that surprise

- Empty archives are noindexed (Confirmed).
- Noindexed pages print no canonical (Confirmed).
- The `images_alt` feature adds a missing alt attribute at render time for images printed through `wp_get_attachment_image()` (featured and product images), and generates alt text on upload (`ImagesAlt.php`, Confirmed in source). Rendered alt can look fine while the stored `_wp_attachment_image_alt` is empty; report both.

## Never

- Write `slim_seo[nofollow]`; the key does not exist.
- Turn features off as a side effect.
