# SiteSEO adapter

Implements [contract.md](contract.md). Tested: SiteSEO 1.4.2 (free), WooCommerce 11.2.1. Evidence: matrix sections 1, 3, 10, 11, 12.

SiteSEO is confirmed as a full suite: titles, descriptions, canonical, robots, social, sitemaps, redirects, and robots.txt. Its storage layout mirrors SEOPress with a `siteseo` prefix.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `siteseo/siteseo.php`, constant `SITESEO_VERSION` | Confirmed |
| Pro | `siteseo-pro` | Docs-only |
| Public signature | No HTML comment. `/sitemaps.xml` with stylesheet `/sitemaps.xsl`. A plain JSON-LD block with Organization and ImageObject. No REST namespace | Confirmed |
| Module toggles | Option `siteseo_toggle` | Confirmed |

## Read and write map

Same keys on post meta and term meta:

| Field | Key | Values |
|---|---|---|
| title | `_siteseo_titles_title` | Text, `%%variables%%` allowed |
| description | `_siteseo_titles_desc` | Text |
| canonical | `_siteseo_robots_canonical` | URL |
| noindex | `_siteseo_robots_index` | `yes` = noindex. Empty = template default. No "force index" value |
| nofollow | `_siteseo_robots_follow` | `yes` = nofollow |
| social | `_siteseo_social_*` | Registered (Confirmed); not written by `seo_meta.php` |
| redirect | `_siteseo_redirections_*` | Per-post redirect (free) |

Direct meta writes are honored with no extra step (Confirmed). No focus keyword field in free.

| Access | Read | Write |
|---|---|---|
| WP-CLI | `seo_meta.php get` | `seo_meta.php set … apply` |
| REST | No meta exposed, no namespace | None |
| URL | Rendered tags | None |

## Templates

Option `siteseo_titles_option_name`. Confirmed keys: `titles_sep`, `titles_single_titles[<post_type>][title|description]` (defaults `%%post_title%% %%sep%% %%sitetitle%%` and `%%post_excerpt%%`), `titles_tax_titles[<taxonomy>][title|description]` (default title `%%_category_title%%`). Post types registered after SiteSEO saved its settings (WooCommerce `product`) have no entry until settings are saved again.

## Schema

- Free output: Organization plus ImageObject only, in a plain script tag. Confirmed.
- Filter `siteseo_social_graph_json_ld`. Confirmed in source.
- WooCommerce: WooCommerce's Product block stays. Product owner: `woocommerce`. Confirmed.

## Sitemap

`/sitemaps.xml` index, children like `post-sitemap1.xml`. Enabled by `siteseo_xml_sitemap_option_name[xml_sitemap_general_enable]`; core `wp-sitemap.xml` is then off. Confirmed.

**`product` was missing from the sitemap** when WooCommerce was activated after SiteSEO (Confirmed). `wp-sitemap-robots` must compare public post types against sitemap membership.

## robots.txt

Virtual, and SiteSEO prints **no `Sitemap:` line** (Confirmed). Recommend adding one through SiteSEO's robots.txt setting if the user wants it. Editor storage is Docs-only; hand the user the lines instead of writing the option.

## llms.txt

Mentioned in the dashboard only (Pro / Docs-only). No generator to toggle: draft with `llmstxt.py --generate` and hand it over.

## Redirects

Per-post redirect meta `_siteseo_redirections_*` (free, Confirmed keys). A redirect manager and 404 log are Pro (Docs-only).

## Free versus paid

Pro (Docs-only): advanced schema types (Product, FAQ, local business), redirect manager, broken link checker, Google News and video sitemaps.

## Defaults that surprise

- Noindexed pages keep their canonical (Confirmed). Not a bug.
- **Product search results were indexable** (`index`), overriding WooCommerce's noindex (Confirmed). Report it as a catalog indexation finding.

## Never

- Assume `product` is in the sitemap.
- Write `_siteseo_robots_index` with any value other than `yes` or empty.
