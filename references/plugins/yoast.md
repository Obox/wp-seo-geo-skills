# Yoast SEO adapter

Implements [contract.md](contract.md). Tested: Yoast SEO 28.7 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 2, 3, 10, 11.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `wordpress-seo/wp-seo.php`, constant `WPSEO_VERSION` | Confirmed |
| Premium | `wordpress-seo-premium` | Docs-only |
| WooCommerce add-on | `wpseo-woocommerce` (Yoast WooCommerce SEO) | Docs-only |
| Public signature | `<!-- This site is optimized with the Yoast SEO plugin v… -->`, `class="yoast-schema-graph"`, REST field `yoast_head_json` | Confirmed |

## Read and write map

Posts, pages, and products (post meta):

| Field | Key | Values |
|---|---|---|
| title | `_yoast_wpseo_title` | Text, may contain `%%variables%%` |
| description | `_yoast_wpseo_metadesc` | Text |
| canonical | `_yoast_wpseo_canonical` | URL |
| noindex | `_yoast_wpseo_meta-robots-noindex` | `1` noindex, `2` force index, `0` or empty = post type default |
| nofollow | `_yoast_wpseo_meta-robots-nofollow` | `1` nofollow |
| advanced robots | `_yoast_wpseo_meta-robots-adv` | Comma list (`noarchive`, `nosnippet`, `noimageindex`) |
| focus keyword | `_yoast_wpseo_focuskw` | Text |
| social | `_yoast_wpseo_opengraph-title`, `-description`, `-image`, `-image-id`; `_yoast_wpseo_twitter-title`, `-description`, `-image`, `-image-id` | Text / URL / attachment ID |

Terms (including `product_cat`): one option, `wpseo_taxonomy_meta[taxonomy][term_id]`, with keys `wpseo_title`, `wpseo_desc`, `wpseo_canonical`, `wpseo_noindex` (`noindex`, `index`, `default`), `wpseo_focuskw`.

**Indexables.** The frontend reads `wp_yoast_indexable`, not meta. Three Confirmed rules:

1. Post meta written while Yoast is active is picked up by Yoast's post-meta watcher at the end of the request.
2. Term option writes are not picked up. Call `wp_update_term( $id, $taxonomy )` afterwards (`seo_meta.php` does this).
3. **Indexables are only saved when `wp_get_environment_type()` is `production`** (`Indexable_Helper::should_index_indexables()`, filter `Yoast\WP\SEO\should_index_indexables`). On a `staging`, `development`, or `local` site, meta writes are stored but any page that already has an indexable row keeps rendering the old values. A staging clone of production is exactly this case. `seo_meta.php` warns when it detects it. Confirmed 2026-10-15: title and noindex stored, rendered output unchanged until indexing was allowed.

Meta changed while Yoast was inactive (another suite's migration) leaves indexables stale. `wp yoast index --reindex` rebuilds them. On a non-production environment it prints "Indexables can only be created on production environments" and does nothing (Confirmed in source). Treat a reindex as a settings change: state it in the preflight.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | `yoast_head_json` on every public type (rendered values, read-only). With auth, `meta._yoast_wpseo_title`, `_metadesc`, `_focuskw` on `post` only | `POST /wp/v2/posts/<id>` with `meta` for those three keys on `post` only. Pages, products, and terms have no REST write path |
| URL | Rendered tags | None |

## Templates

Option `wpseo_titles`. Confirmed keys: `title-<post_type>`, `metadesc-<post_type>`, `noindex-<post_type>`, `title-tax-<taxonomy>`, `metadesc-tax-<taxonomy>`, `noindex-tax-<taxonomy>`, `title-ptarchive-<post_type>`, `separator` (default `sc-dash`). Product keys: `title-product`, `metadesc-product`, `title-tax-product_cat`, `metadesc-tax-product_cat`, `title-ptarchive-product`.

Variables seen in stored defaults (Confirmed): `%%title%%`, `%%page%%`, `%%sep%%`, `%%sitename%%`, `%%term_title%%`, `%%pt_plural%%`. Others such as `%%excerpt%%`, `%%category%%`, `%%primary_category%%` are Docs-only. Default post title: `%%title%% %%page%% %%sep%% %%sitename%%`. Taxonomy defaults also set `noindex-tax-post_format` to true.

## Schema

- Free output: a connected `@graph` (WebPage, WebSite, Organization or Person, BreadcrumbList, Article on posts) in `script.yoast-schema-graph`. Confirmed.
- Extend with `wpseo_schema_graph_pieces` (add a piece) or `wpseo_schema_graph` (edit the final graph), in a child theme or a site plugin. Confirmed in source.
- WooCommerce, free: Yoast does not touch Product. WooCommerce core prints its own Product block, and the page ends up with two BreadcrumbLists (Yoast's and WooCommerce's). Product owner: `woocommerce`. Confirmed.
- WooCommerce SEO add-on: merges Product into the Yoast graph and removes the duplicate breadcrumb. Docs-only; skip its fields unless `wpseo-woocommerce` is active.

## Sitemap

`/sitemap_index.xml` (also served at `/sitemap.xml`). Core `wp-sitemap.xml` is disabled while `wpseo[enable_xml_sitemap]` is true. A post type or taxonomy set to noindex in templates (`noindex-<type>`) is left out of the sitemap (Docs-only). Filter `wpseo_sitemap_exclude_post_type`.

## robots.txt

Yoast adds a `# START YOAST BLOCK` section to the virtual file through the `robots_txt` filter (priority 99999). Its Tools > File editor writes a **physical** `robots.txt`, which then overrides every virtual rule (Confirmed). Skills never create that file. Give the user the exact lines to paste and tell them it becomes a physical file.

## Redirects

Premium only (Docs-only). With free Yoast, the redirect owner is whatever standalone plugin `wp-detect` reports, or none.

## llms.txt

Options `wpseo[enable_llms_txt]` and `wpseo[llms_txt_selection_mode]` (plus `wpseo_llmstxt`). Yoast writes a **physical** `llms.txt` at the home path as soon as the option turns on (its `update_option_wpseo` watcher), refreshes it weekly by cron (`wpseo_llms_txt_population`), and removes it when the option turns off (Confirmed). Toggle with `suite_settings.php llms on|off` after the user accepts that Yoast will manage a file in the web root; check for a hand-made file first.

## Free versus paid

Skip unless the add-on is active: redirects, multiple focus keyphrases, related keyphrases, internal-linking suggestions (Premium); Product schema merge, product GTIN/brand fields (WooCommerce SEO). Docs-only.

## Defaults that surprise

- Noindexed pages print no canonical (Confirmed). Not a bug.
- Pagination `%%page%%` is empty on page 1.

## Never

- Write `wp_yoast_indexable` rows directly.
- Write `_yoast_wpseo_*` meta while Yoast is inactive.
- Report a write as rendered on a non-production environment without re-fetching the page.
- Use the File editor on the user's behalf.
