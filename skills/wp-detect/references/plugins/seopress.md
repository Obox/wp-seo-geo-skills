# SEOPress adapter

Implements [contract.md](contract.md). Tested: SEOPress 10.3 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 3, 10, 11, 12.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `wp-seopress/seopress.php`, constant `SEOPRESS_VERSION` | Confirmed |
| Pro | `wp-seopress-pro` | Docs-only |
| White label | Pro can rename the plugin in the admin. Detection uses the constant, so it still works. Report the real name (`SEOPress`) and, if different, the label the client sees (`\SEOPress\Helpers\WhiteLabel::pluginName()`, filter `seopress_white_label_plugin_name`) | Confirmed in source |
| Public signature | No HTML comment. `id="website-schema"` on the home page only. REST namespace `seopress/v1`. `/sitemaps.xml` with stylesheet `/sitemaps_xsl.xsl` | Confirmed |
| Module toggles | Option `seopress_toggle` | Confirmed |

## Read and write map

Same keys on post meta and term meta:

| Field | Key | Values |
|---|---|---|
| title | `_seopress_titles_title` | Text, `%%variables%%` allowed |
| description | `_seopress_titles_desc` | Text |
| canonical | `_seopress_robots_canonical` | URL |
| noindex | `_seopress_robots_index` | `yes` = noindex. Empty = template default. No "force index" value |
| nofollow | `_seopress_robots_follow` | `yes` = nofollow |
| focus keyword | `_seopress_analysis_target_kw` | Comma list (posts) |
| social | `_seopress_social_fb_title`, `_fb_desc`, `_fb_img` (+ `_attachment_id`, `_width`, `_height`), `_seopress_social_twitter_title`, `_twitter_desc`, `_twitter_img` | Text / URL |
| redirect | `_seopress_redirections_*` | Per-post redirect (free) |

Direct meta writes are honored with no extra step (Confirmed, including og title).

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | All `_seopress_*` meta is registered on every post type (auth). Also `seopress/v1/posts/{id}` and `seopress/v1/posts/by-url` | `POST /wp/v2/<type>/<id>` with `meta` (auth). Terms: no REST write |
| URL | Rendered tags | None |

## Templates

Option `seopress_titles_option_name`. Confirmed keys: `seopress_titles_sep`, `seopress_titles_single_titles[<post_type>][title|description|noindex|nofollow]`, `seopress_titles_tax_titles[<taxonomy>][title|description|noindex]`. `post_tag` is **noindexed by default** (`noindex = 1`). Post types registered after SEOPress saved its settings (WooCommerce `product`) have no entry until settings are saved again.

Variables: `%%post_title%%`, `%%sep%%`, `%%sitetitle%%`, `%%tagline%%`, `%%post_excerpt%%`, `%%_category_title%%`, `%%term_description%%`, `%%current_pagination%%`, `%%wc_single_price%%` and other `%%wc_*%%` (Docs-only).

## Schema

- Free output: WebSite on the home page only (`script#website-schema`). Nothing on posts or products. Confirmed.
- Extension: the `seopress_schemas_*` filter family. Confirmed in source.
- WooCommerce: only WooCommerce's Product block on products. Product owner: `woocommerce`. Confirmed. Pro adds automatic and manual Product schema (Docs-only).

## Sitemap

`/sitemaps.xml` index. Enabled by `seopress_xml_sitemap_option_name[seopress_xml_sitemap_general_enable]`; core `wp-sitemap.xml` is then off. Confirmed.

**`product` was missing from the sitemap** when WooCommerce was activated after SEOPress (Confirmed).

## robots.txt

Virtual; points to `/sitemaps.xml`. The robots.txt editor is **Pro** (Docs-only). With free SEOPress, leave the virtual file in place and report what it serves.

## llms.txt

No llms.txt generator verified in the free plugin. Draft with `llmstxt.py --generate` and hand it over.

## Redirects

Per-post redirect meta (free, Confirmed keys). Redirect manager, 404 monitoring, and imports are Pro (Docs-only).

## Free versus paid

Pro (Docs-only): robots.txt and .htaccess editors, redirect manager, Product/FAQ/local business schema, WooCommerce SEO fields, white label, Google News and video sitemaps. Skip unless `wp-seopress-pro` is active.

## Defaults that surprise

- **Cart, checkout, and my-account render `index, follow`**, overriding WooCommerce core's noindex (Confirmed). Report as a high-severity catalog indexation finding; the fix is in SEOPress per-page robots or templates.
- `post_tag` archives are noindexed.
- Noindexed pages print no canonical (Confirmed).

## Never

- Use SEOPress Pro's .htaccess editor; the pack never edits `.htaccess`.
- Assume `product` is in the sitemap.
