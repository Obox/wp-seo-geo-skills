# All in One SEO adapter

Implements [contract.md](contract.md). Tested: All in One SEO 5.0.3 (free, "Lite"), WooCommerce 11.2.1. Evidence: matrix sections 1, 2, 3, 10, 11.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `all-in-one-seo-pack/all_in_one_seo_pack.php`, constant `AIOSEO_VERSION` | Confirmed |
| Pro | `all-in-one-seo-pack-pro` | Docs-only |
| Public signature | `<!-- All in One SEO x.y.z - aioseo.com -->`, `<meta name="generator" content="All in One SEO (AIOSEO) x.y.z">`, `class="aioseo-schema"`, REST field `aioseo_head_json` | Confirmed |

## Read and write map

AIOSEO stores per-post SEO in its own table, `wp_aioseo_posts`. `_aioseo_*` post meta exists but the frontend ignores it (Confirmed). The row does not exist until AIOSEO saves the post.

| Field | Column | Values |
|---|---|---|
| title | `title` | Text, `#tags` allowed |
| description | `description` | Text |
| canonical | `canonical_url` | URL |
| robots | `robots_default`, `robots_noindex`, `robots_nofollow` (plus `robots_noarchive`, `robots_nosnippet`, …) | `robots_default = 1` means "use the template"; the other columns apply only when it is `0` |
| focus keyword | `focus_keyword` (5.x). Older rows hold it in `keyphrases` JSON; AIOSEO copies it across on load | Text |
| social | `og_title`, `og_description`, `twitter_title`, `twitter_description` | Text |

Safe write path: `\AIOSEO\Plugin\Common\Models\Post::getPost( $id )`, set fields, `->save()`. `getPost()` returns an unsaved model when no row exists; setting `post_id` and saving creates it. `seo_meta.php` uses this path. Confirmed for title, description, noindex, focus keyword, and og title (rendered).

Rows survive deactivation and come back into effect on reactivation (Confirmed). A site that once ran AIOSEO can have stale rows; `wp-migration-check` should read them.

**Terms:** per-term SEO (`wp_aioseo_terms`) is Pro. Free AIOSEO has no term storage: `product_cat` titles come from templates only. `seo_meta.php` refuses term writes. Confirmed.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` (posts only) |
| REST | Read-only `aioseo_head`, `aioseo_head_json`, `aioseo_meta_data`, `aioseo_breadcrumb*` fields | None documented for free. Do not write `_aioseo_*` meta over REST: it is ignored |
| URL | Rendered tags | None |

## Templates

Option `aioseo_options_dynamic` (JSON). Confirmed keys: `searchAppearance.postTypes.<post_type>.title` (default `#post_title #separator_sa #site_title`), `.metaDescription` (default `#post_excerpt` or `#post_content`), and `searchAppearance.taxonomies.<taxonomy>.*`. Global settings in `aioseo_options` (JSON): `searchAppearance.global.separator` (default `&#45;`), `siteTitle` (`#site_title #separator_sa #tagline`). Product and `product_cat` entries are null until AIOSEO's settings are saved after WooCommerce is active; AIOSEO falls back to its defaults.

Tags: `#post_title`, `#separator_sa`, `#site_title`, `#tagline`, `#post_excerpt`, `#post_content`, `#taxonomy_title`, `#page_number`.

## Schema

- Free output: one `@graph` in `script.aioseo-schema` (WebPage, WebSite, Organization or Person, BreadcrumbList, Article). Confirmed.
- Extend with the `aioseo_schema_output` filter (final graph array). Confirmed.
- WooCommerce, free: AIOSEO's graph plus a separate WooCommerce Product block. Product owner: `woocommerce`. Confirmed. Pro adds Product schema features (Docs-only).

## Sitemap

`/sitemap.xml` (also `/sitemap_index.xml`). `aioseo_options` `sitemap.general.enable` (default true) turns it on; core `wp-sitemap.xml` is then off. Post types and taxonomies to include: `sitemap.general.postTypes.included`, `sitemap.general.taxonomies.included`.

**Unresolved:** on a fresh install the index listed only `addl`, `category`, and `product_cat`; post and product sitemaps were missing. Do not claim AIOSEO's default sitemap contents. Fetch the index and report what is there.

## robots.txt

Rules in `aioseo_options` `tools.robots.rules` (virtual). Confirmed. AIOSEO can import a physical file; skills do not trigger that. Each rule is a JSON string `{"userAgent":"GPTBot","directive":"disallow","fieldValue":"/"}`; `tools.robots.enable` turns them on, and AIOSEO merges them per user agent with the core output (Confirmed in code). `suite_settings.php robots` converts a proposed file into these rules (Allow and Disallow only).

## llms.txt

`aioseo_options` `sitemap.llms.enable` (default false) and `sitemap.llms.advancedSettings` (title `#site_title`, description `#tagline`, `linksPerPostTax` 1000, post types, taxonomies). AIOSEO writes a **physical** `llms.txt` next to `wp-content` through Action Scheduler (daily) and deletes it when disabled (Confirmed in code). Toggle with `suite_settings.php llms on|off` after the user accepts that AIOSEO will manage a file in the web root.

## Redirects

Pro add-on (Docs-only). Free AIOSEO has no redirect owner.

## Free versus paid

Pro (Docs-only): term SEO, redirects, Product and local business schema, news and video sitemaps, link assistant. Skip those fields unless Pro is active.

## Never

- Write `_aioseo_*` post meta and expect it to render.
- Write `wp_aioseo_posts` with raw SQL when the model is available.
- Propose term-level SEO on free AIOSEO; propose a template change instead.
