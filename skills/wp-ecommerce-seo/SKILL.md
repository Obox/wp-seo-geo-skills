---
name: wp-ecommerce-seo
description: >
  WooCommerce SEO audit and safe fixes for WordPress shops. Finds products with no, thin, or duplicated (boilerplate)
  descriptions, product images without alt text, empty and thin product categories, uncategorized products, Product
  schema printed by two systems or missing, Offer availability that disagrees with stock, out-of-stock and hidden
  products in the index, cart, checkout, account, and product search pages indexable or in the sitemap, sort and filter
  URLs left indexable, paginated archives canonicalized to page 1, the shop page competing with a category, and
  WooCommerce coming soon mode. Works through the active SEO suite (Yoast SEO, Rank Math, AIOSEO, SiteSEO, SureRank,
  SEOPress, The SEO Framework, Slim SEO, or none), Elementor, Bricks, or Divi product content, and any theme. Price,
  stock, SKU, GTIN, attributes, variations, orders, and customers are read-only. Use when the user asks about
  "WooCommerce SEO", "product page SEO", "category page SEO", "duplicate product descriptions", "product schema",
  "out of stock SEO", "filter URLs in Google", or "product image alt text".
license: MIT
---

# wp-ecommerce-seo

The shop-specific skill. It runs only when `wp-detect` reports WooCommerce. Catalog content, Product schema, and catalog indexation are checked together because one decision (who owns Product, whether a hidden product should be indexed) changes the others.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

1. Run `wp-detect`. Stop if `woocommerce.active` is false: send the user to `wp-seo-audit`.
2. Read from the fingerprint: `seo.adapter`, `woocommerce.product_schema_owner`, `woocommerce.coming_soon` and `coming_soon_store_only`, `woocommerce.addons`, `builder`, `theme.adapter`, and the conflicts `multiple-product-schema`, `no-product-schema`, `woocommerce-coming-soon`.
3. Load `shared/safety.md`, `shared/output.md`, `plugins/woocommerce.md` (the shop adapter: storage, schema owner table, indexation table per suite, write paths), the suite adapter, the builder adapter when products use one, and the theme adapter (Hello Elementor prints the short description as a second meta description; themes with Product microdata add a second owner).

If coming soon mode is on, say so first. Crawlers see a placeholder on store pages (or the whole site), so every rendered result below describes the placeholder, not the shop.

## 2. Run

```bash
S=../wp-detect/scripts
python3 $S/shop_audit.py https://shop.example --wp "wp --path=/srv/site"   # full depth (WP-CLI)
python3 $S/shop_audit.py https://shop.example                              # URL only: Store API + rendered pages
python3 $S/shop_audit.py URL --wp "..." --sample 8 --limit 1000            # more products schema-checked / read

wp eval-file $S/woo_catalog.php product <id>          # one product: descriptions, images with alt, read-only context
wp eval-file $S/woo_catalog.php categories            # product_cat: products, description words, thin flag
wp eval-file $S/seo_meta.php get post <id>[,<id>]     # stored product SEO fields (products are posts)
wp eval-file $S/seo_meta.php get term <term_id>       # stored product_cat SEO fields
python3 $S/schema_check.py https://shop.example/product/x/   # full Product / Offer validation on one product
python3 $S/page_check.py https://shop.example/product/x/ --wp "..."   # one product page end to end
```

`shop_audit.py` reads the catalog through `woo_catalog.php` (WP-CLI) or the public Store API `wc/store/v1` (URL only), renders a sample of product pages (variable and out-of-stock products first), the shop and the largest category with sort and filter parameters, and page 2 of each. Its `not_checked` list names what URL-only mode cannot see (private and hidden products, GTIN, stored meta, empty categories, out-of-stock and hidden indexation, variation canonicals). Report those as not measured.

With REST credentials instead of WP-CLI, use `rest-api-recipes.md` for reads; stored meta for most suites is not exposed over REST by default.

## 3. Interpret

| `shop_audit.py` code | Severity | Meaning | Owner of the fix |
|---|---|---|---|
| `coming-soon` | critical | Store pages (or the site) show a placeholder to crawlers | WooCommerce → Settings → Site visibility. The user's call; never toggled by this pack |
| `product-no-description` | high | No short and no long description | Content: short via `woo_catalog.php set short`, long via `builder_content.php` or the product editor |
| `product-duplicate-long`, `product-duplicate-short` | medium | Identical text on several products (grouped by a hash of the visible text) | Content. Usually manufacturer or template boilerplate; rewrite the most important products first |
| `product-thin` | review | Long description under 50 words | Content, when the product earns or could earn search traffic |
| `product-no-image`, `product-image-alt` | medium, low | No image; featured or gallery images with an empty alt | Alt through `builder_content.php` `set_alt` (media library alt). Images themselves are the user's |
| `product-uncategorized` | medium | Visible product with no category, or only Uncategorized: no category page links to it | Catalog decision for the user in WooCommerce; this pack does not change product terms |
| `product-no-gtin` | info | No product has a GTIN, UPC, EAN, or ISBN | Recommendation only: GTINs are entered in WooCommerce (read-only here) |
| `category-empty`, `category-thin` | review | No products; fewer than 3 products or under 50 words of description | Category intro via `woo_catalog.php set catdesc`, or a noindex decision through the suite (IDs listed) |
| `shop-indexation` | high, medium, review | From `woo_catalog.php indexation`: cart, checkout, account, or product search indexable or in the sitemap; products or categories missing from the sitemap; out-of-stock and hidden products indexable | Suite sitemap and robots settings (one change set). `review` items are decisions, not errors |
| `variation-canonical` | high | A `?attribute_*=` URL does not canonicalize to its parent | Suite canonical settings or the theme; never retitle a variation |
| `facet-indexable` | medium | A sort or filter URL is indexable with no canonical to the clean archive | Suite canonical (all eight suites canonicalize core facets; with no suite, core prints no archive canonical) |
| `pagination-canonical`, `pagination-noindex` | medium, review | Page 2 canonicalizes to page 1, or is noindexed | Suite archive settings; paginated pages should self-canonicalize and stay indexable |
| `shop-category-overlap` | medium | Shop page and the largest category share their title and H1 head terms | Retitle the shop page or the category (wp-meta-optimizer, products cap) |
| `schema-no-product` | medium | Product page with no Product structured data | Decide the owner (`plugins/woocommerce.md`); SureRank free removes WooCommerce's block |
| `schema-duplicate-product` | high | Product from two systems (suite plus WooCommerce, theme microdata, builder widget) | Turn the non-owner off through its adapter switch, with the user's yes |
| `schema-no-offer` | high | Product without price and availability | The owner; price itself is WooCommerce data |
| `schema-availability` | high, medium | Offer availability disagrees with stock status | The owner's settings or a cache (flush, then re-check) |

`stats` summarises the catalog. `meta_sources` counts products and categories whose title and description are stored per item versus produced by the suite template: when nearly all are `template`, fix the template, not hundreds of products. `facets`, `pagination`, `schema_sample`, and `indexation` carry the evidence behind each finding.

Expected per-suite behaviour (which suites list cart and checkout in the sitemap, which leave `product_cat` out) is in the indexation table in `plugins/woocommerce.md`. A finding that matches that table is still a finding; it tells the user the default needs a settings change.

## 4. Decide the fix

| Area | Approach |
|---|---|
| Product and category titles and descriptions | Template first when `meta_sources` shows templates: Yoast `title-product`, `metadesc-product`, `title-tax-product_cat`; Rank Math `pt_product_*`, `tax_product_cat_*`; AIOSEO `searchAppearance.postTypes.product.*`; other suites in their adapter. Variables differ per suite (`migration-map.md`). Per-product values for the products that matter, through `wp-meta-optimizer` rules: product name plus the attribute buyers search for, no price, stock, or rating in stored text |
| Descriptions | Unique, written for shoppers first: what it is, who it is for, the facts that differ from similar products. Never invent specifications; use the read-only context (attributes, brand) and what the user supplies. The short description shows above the fold on most themes, and as a meta description under Hello Elementor |
| Category pages | An intro that answers what the range covers and how to choose, plus links to subcategories or buying guides. Products in Uncategorized need a real category (user's catalog decision) |
| Product schema | One owner (fingerprint `product_schema_owner`, confirmed by `schema_sample.product_emitters`). Missing fields the owner can already express (brand, GTIN, reviews) are filled in WooCommerce data by the user, or through the owner's filter (`wp-schema`). Never a second block |
| Out-of-stock products | Temporarily out of stock: keep indexed with `OutOfStock` availability. Discontinued: the user decides between keeping the page with alternatives or redirecting through the suite's redirect manager. Never unpublish or delete |
| Hidden products | Hidden for a reason (wholesale, bundles-only) usually should not be indexed or in the sitemap; a noindex decision lists every product ID in the dry run |
| Cart, checkout, account, product search | WooCommerce core noindexes them; remove them from the suite sitemap with the suite's exclusion setting (one change set). SEOPress left them indexable in testing |
| Facets and pagination | Rely on the suite's canonical for core sort and filter parameters. Filter plugins (FacetWP, WOOF, FiboSearch, and similar) are out of scope: name them and stop. Pagination: self-canonical, indexable |
| GEO handoff | Product and category passages go to `wp-geo-citability`; the catalog section of llms.txt to `wp-llmstxt` |

## 5. Apply

Follow `shared/safety.md`: preflight with backup or staging confirmation, scope stated as IDs, a dry-run table, approval by row, apply once, read back, rollback note. Stop at the first error. The paths below go into a change file run by `safe_write.py`, which enforces all of that, counts products and product categories together against the cap of 10, and refuses any price, stock, SKU, or attribute field:

```bash
cat > .wp-seo-geo/changes.json <<'JSON'
{"changes": [
  {"script": "seo_meta.php", "args": ["set", "post", "13,15", "description=..."]},
  {"script": "woo_catalog.php", "args": ["set", "catdesc", "17", "b64:<base64 text>"]}
]}
JSON
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site"                 # preflight + dry run table
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply \
  --confirm "<the user's backup or staging statement, verbatim>" [--user <admin>]       # apply once, read back, rollback file
```

| Target | Path | Cap |
|---|---|---|
| Product or `product_cat` SEO fields | `seo_meta.php set post|term <ids> title=... description=...` | 10 per batch (enforced) |
| Suite product templates | Suite settings, one change set (`wp-meta-optimizer`) | 1 change set |
| Short description | `woo_catalog.php set short <id> b64:<text>` | 10 per batch |
| Category description | `woo_catalog.php set catdesc <term_id> b64:<text>` | 10 per batch |
| Long description | `builder_content.php edit <product_id> b64:<edits>` (format from `description_owner`) | 10 classic or blocks, 5 builder |
| Image alt | `builder_content.php edit <product_id> b64:<edits>` with `{"op":"set_alt","attachment_id":N,"alt":"..."}` | 10 products |
| Product noindex | `seo_meta.php set post <ids> noindex=true` after the user approves the listed IDs | 10 per batch |

Divi, Bricks, and Flatsome product content is dry-run only in v1: hand the user the exact text to change in the builder. `set_alt` edits still apply on any format because alt lives in the media library. The runner prints the read-back per change and a ROLLBACK block, and saves the rollback file; keep both in the report.

After applying, re-run `shop_audit.py` (same arguments) and confirm the targeted findings are gone and no new `schema-*` or `shop-indexation` finding appeared. Flush the page cache first if one is active (`wp-cli-recipes.md`).

## Rules

- Read-only by default. Price, regular and sale price, stock, stock status, SKU, GTIN/MPN/EAN, attributes, variations, catalog visibility, product terms, orders, customers, and coupons are never written. A request to change them gets the WooCommerce screen where the user can do it.
- One SEO suite owns titles and descriptions; one system owns Product schema. Never turn off WooCommerce structured data or a suite's WooCommerce module unless the user asks for exactly that.
- A variation URL is never a page to retitle or describe.
- Never unpublish, trash, delete, or change the visibility of a product to fix an indexation finding.
- No noindex inside a bulk thin-content pass without every product and category ID listed in the dry run.
- Descriptions use facts from the product, the read-only context, or the user. No invented specifications, reviews, or ratings.
- No bulk search-replace on builder meta; no edits to parent theme files, plugin files, `wp-config.php`, or `.htaccess`.

Evidence: `evals/verify/results/ecommerce-combos.txt` (`evals/verify/ecommerce_combos.py`): Rank Math with Elementor and Hello Elementor, and Yoast with Astra, in WP-CLI and URL-only modes, plus a theme-microdata duplicate, coming soon mode, WooCommerce with no suite (indexable facets, page 2 canonicalized to page 1), and the dry-run and refusal paths.

## License and attribution

MIT. Adapted from nowork-studio/notfair-plugin `seo/ecommerce-seo/WORKFLOW.md` and `seo/image-seo/WORKFLOW.md` (MIT, Copyright (c) 2026 Toprank Contributors). Changes: rewritten for WooCommerce on WordPress; kept the faceted-navigation, pagination, variant-canonical, out-of-stock, thin and duplicate product page, and Product/Offer checks and the alt-text guidance; replaced platform-agnostic advice with measured per-suite behaviour, a script (`shop_audit.py`) that reads the catalog through WP-CLI or the Store API, Product schema ownership, builder-aware description writes, and read-only commerce data.
