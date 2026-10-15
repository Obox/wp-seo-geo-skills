# WooCommerce adapter

Load after the SEO suite file whenever `fingerprint.woocommerce.active` is true. It covers what is specific to shops: products, product categories and tags, Product schema ownership, catalog indexation, and the few text fields a skill may write. Shop-wide workflows live in `wp-ecommerce-seo`; every other skill uses this file when its target is a product, a product taxonomy, or a store page.

Tested: WooCommerce 11.2.1 on WordPress 7.1.3, with each of the eight suites (free). Evidence: Verification Matrix sections 10 to 13, `evals/verify/results/woo-catalog.txt` (`evals/verify/woo-catalog-test.sh`), `results/shop-*.json`, and `results/ecommerce-combos.txt` (`evals/verify/ecommerce_combos.py`, `scripts/shop_audit.py`).

## Detect

From the fingerprint (`scripts/detect.php`, `scripts/detect_url.py`):

| Field | Meaning |
|---|---|
| `woocommerce.version` | `WC_VERSION` |
| `woocommerce.pages` | Shop, cart, checkout, my-account page IDs (`wc_get_page_id()`) |
| `woocommerce.product_count` | Published products |
| `woocommerce.coming_soon`, `coming_soon_store_only` | Options `woocommerce_coming_soon` and `woocommerce_store_pages_only`. Raises `woocommerce-coming-soon` (critical) off local/staging |
| `woocommerce.product_schema_owner` | `woocommerce`, `rankmath`, `yoast` (add-on), `none`, or `unknown`. Rendered evidence beats the rule table below |
| `woocommerce.addons` | Yoast WooCommerce SEO, Subscriptions, Bookings, Bundles, Composite, Brands. Only flagged; extensions are out of scope in v1 |

URL-only mode: the Store API `wc/store/v1/products` is public and returns name, slug, descriptions, SKU, prices, images, and categories (Confirmed). `wc/v3` needs authentication (anonymous gets 401, Confirmed).

Builder-owned product content: a product with `_elementor_edit_mode = builder` has its long description in Elementor data, not `post_content`. `woo_catalog.php` reports this as `description_owner` (`elementor`, `bricks`, `divi`, `flatsome`, `blocks`, `classic`). Theme Builder product templates (Elementor Pro, Bricks, Divi Theme Builder, Flatsome UX Builder) live in separate template posts and do not move product text (Docs-only).

## Read: `scripts/woo_catalog.php`

In an installed pack the path is `../wp-detect/scripts/woo_catalog.php`. Output sits between the `WP-SEO-GEO RESULT` markers like the other scripts.

```bash
wp eval-file woo_catalog.php products [limit]   # one row per product, default 200
wp eval-file woo_catalog.php product 42         # descriptions, images with alt, read-only context
wp eval-file woo_catalog.php categories         # product_cat: count, description words, thin flag
wp eval-file woo_catalog.php tags               # product_tag, same shape
wp eval-file woo_catalog.php indexation         # store pages + special products: robots, canonical, sitemap
wp eval-file woo_catalog.php indexation no-http # IDs and URLs only, when loopback requests are blocked
```

| Data | Storage (Confirmed) |
|---|---|
| Long description | `post_content` (or builder data, see `description_owner`) |
| Short description | `post_excerpt` |
| Featured image, gallery | `_thumbnail_id`; `_product_image_gallery` (comma-separated IDs) |
| Image alt | Attachment meta `_wp_attachment_image_alt` |
| Category and tag description | Term `description` (`product_cat`, `product_tag`) |
| Category display, thumbnail | Term meta `display_type`, `thumbnail_id` |

**Read-only context** (`product` → `context`): SKU `_sku`, GTIN `_global_unique_id`, `_price` / `_regular_price` / `_sale_price`, `_stock_status`, brand (`product_brand`), attribute names, and catalog visibility from the `product_visibility` taxonomy. Skills use these to decide indexation and to check that the Product schema owner can express them. They are never rewritten, "improved", or written back.

**Variations** are child `product_variation` posts. `product <variation id>` refuses, and `seo_meta.php` refuses variation targets. Variation URLs (`?attribute_size=S`) canonicalize to the parent under every suite (Confirmed).

SEO fields for products and product taxonomies come from `seo_meta.php get post|term` (products are posts). AIOSEO free stores no term SEO; see `aioseo.md`.

## Product schema owner

| Active suite (free) | Product JSON-LD on a product page (Confirmed) | Owner |
|---|---|---|
| None | WooCommerce core block | `woocommerce` |
| Yoast | Yoast graph plus the WooCommerce block (two BreadcrumbLists) | `woocommerce` (`yoast` with the WooCommerce SEO add-on, Docs-only) |
| Rank Math | Rank Math replaces WooCommerce's block when its WooCommerce module is on | `rankmath` |
| AIOSEO, SiteSEO, SEOPress | Their own graph (if any) plus the WooCommerce block | `woocommerce` |
| SureRank | WooCommerce's block removed, nothing added | `none` |
| TSF, Slim SEO | Their graph plus the WooCommerce block (two BreadcrumbLists) | `woocommerce` |

Pro editions of Rank Math, AIOSEO, SEOPress, SiteSEO, and SureRank add Product features (Docs-only); the fingerprint reports `unknown` until a rendered page settles it. Themes with microdata (`itemtype=.../Product`) add a second owner and raise `multiple-product-schema`.

To fix a missing field (GTIN, brand, review), change it in the owner: WooCommerce product data for core (read-only for this pack, so it is a recommendation), or the suite's schema filter. Never add a second Product block from a theme, builder widget, or snippet.

## Catalog indexation

`woo_catalog.php indexation` fetches the shop, cart, checkout, my-account, a product-search URL, a sample product and category, out-of-stock, hidden and partly hidden products, and a variation URL from the server. For each it reports robots, canonical, title, JSON-LD types, and sitemap membership, and it lists `findings`.

| Behaviour (Confirmed, `results/woo-catalog.txt`) | None | Yoast | Rank Math | AIOSEO | SiteSEO | SureRank | SEOPress | TSF | Slim SEO |
|---|---|---|---|---|---|---|---|---|---|
| Cart, checkout, account noindex | yes | yes | yes | yes | yes | yes | **no** | yes | yes |
| Cart, checkout, account in sitemap | yes | yes | yes | yes | yes | yes | yes | no | yes |
| Product search noindex | yes | yes | yes | yes | **no** | yes | yes | yes | yes |
| Out-of-stock product in sitemap | yes | yes | yes | yes | no¹ | yes | no¹ | yes | yes |
| Hidden product in sitemap | yes | yes | yes | no | no¹ | yes | no¹ | yes | no |
| `product_cat` in sitemap | yes | yes | **no** | yes | yes | yes | yes | yes | yes |

¹ SiteSEO and SEOPress left the `product` post type out of their sitemap entirely when WooCommerce was activated after the suite. That is a missing-products finding, not a deliberate exclusion.

WooCommerce core noindexes cart, checkout, my-account, and product search through `wp_robots`. Suites that build their own sitemap from published pages still list those pages. Noindexed URLs in a sitemap are a mixed signal, worth reporting at medium severity. Remove them through the suite's sitemap exclusion setting (one settings change set), never by unpublishing the page.

Out-of-stock and hidden products are indexable in every combination tested. Whether that is right depends on the shop (temporarily out of stock usually stays indexed; discontinued or hidden-for-a-reason usually does not), so `findings` mark them `review`, not as errors. A noindex decision lists every product ID in the dry run (plan section 5.4).

**Coming soon mode** serves crawlers a placeholder on store pages (or the whole site) while logged-in users see the shop. Check it before trusting any rendered shop result.

**Sitemap caches and gaps** (Confirmed): TSF serves a cached sitemap until its transient expires, so a fresh product may be missing; `wp transient delete --all` is a cache flush, not a write to content, but still ask first on production. AIOSEO's index listed only some child sitemaps while `page-sitemap.xml` and `product-sitemap.xml` served normally (Unresolved; seen on SQLite). `woo_catalog.php` probes those names and reports them as `unlisted_children`.

**Faceted URLs**: core uses `?orderby=`, `?min_price=`/`?max_price=` (block filters), `?filter_<attribute>=`, and `?rating_filter=` on shop and category archives. Under all eight suites, `?orderby=` and `?filter_<attribute>=` on the shop and a category printed a canonical to the clean archive and kept `index` (Confirmed, `results/woo-facets.txt`). With no suite active there is no canonical on archives at all (core only prints canonicals on singular pages), so every sort and filter URL is a separate indexable page: report it as medium. Filter plugins (FiboSearch, FacetWP, WOOF, and similar) are out of scope: name them and stop.

## Write safely

| Target | Path | Cap |
|---|---|---|
| Product and product taxonomy SEO fields | `seo_meta.php set post|term ... [apply]` | 10 per batch |
| Short description | `woo_catalog.php set short <id> b64:<text> [apply]` | 10 per batch (one per call) |
| Category description | `woo_catalog.php set catdesc <term_id> b64:<text> [apply]` | 10 per batch |
| Long description (text, heading level, inline alt) | `builder_content.php edit <id> ...` on the product ID | 10 classic/blocks, 5 builder |
| Featured and gallery image alt | `builder_content.php edit <product_id> b64:<edits>` with `{"op":"set_alt","attachment_id":N,"alt":"..."}` | 10 |

`woo_catalog.php set` is dry-run by default, prints before and after, reads back after `apply`, and prints a rollback command with the previous text in base64. WordPress filters term descriptions through kses on save. If markup is stripped, read-back reports `verified (text matches; markup filtered on save)` with the stored value; show the user the stored value.

The short description shows above the fold on most themes, and Hello Elementor prints it as a second `<meta name="description">` on products (see `../themes/hello-elementor.md`). Rewrite it for shoppers first, then check that it does not fight the suite's meta description.

**Never written by any script in this pack**: price, regular or sale price, stock and stock status, SKU, GTIN/MPN/EAN (`_global_unique_id`), attributes, variations, catalog visibility, orders, customers, coupons. `woo_catalog.php set` accepts only `short` and `catdesc` and refuses variations; `seo_meta.php` refuses variation targets. A request to change any of these is answered with where to do it in WooCommerce, not with a write.

## Conflicts to report

| Conflict | Severity | Source |
|---|---|---|
| `multiple-product-schema` (WooCommerce plus suite, theme microdata, or builder widget) | high | fingerprint |
| `no-product-schema` (SureRank free, or a theme that strips it) | medium | fingerprint |
| `woocommerce-coming-soon` | critical | fingerprint |
| Cart, checkout, account, or product search indexable | high | `indexation` findings |
| Noindexed store pages listed in the sitemap | medium | `indexation` findings |
| Products or `product_cat` missing from the sitemap | medium | `indexation` findings |
| Out-of-stock or hidden products indexable or in the sitemap | review | `indexation` findings |
| Shop page and a top category targeting the same query (same head term in both titles and H1s) | medium | `wp-ecommerce-seo` comparison of rendered titles |
| Variation URL with its own canonical | high | `indexation` findings |
| Product images without alt | low (per image) | `products` → `images_missing_alt` |
| Thin categories (fewer than 3 products or under 50 words of description) | review | `categories` → `thin` |

## Never

- Turn off WooCommerce structured data or a suite's WooCommerce module unless the user asks for exactly that.
- Noindex products or categories inside a bulk thin-content pass without listing every ID in the dry run.
- Treat a variation URL as a page to retitle or describe.
- Write commerce data (list above), even when asked to "fix" a schema warning about it.
- Rewrite builder-owned descriptions through `woo_catalog.php` or `wp_update_post`; use `builder_content.php`, which knows the builder's storage.
- Unpublish, trash, or change the visibility of a product to fix an indexation finding.
