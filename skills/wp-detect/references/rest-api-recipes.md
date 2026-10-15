# REST API recipes

For sites where WP-CLI is not available. Reads work for any Application Password user who can edit the content; writes are limited to what each suite exposes (`shared/access-levels.md`, REST exposure table). Everything here was run on the test site unless marked Docs-only.

## Credentials

1. The user creates an Application Password in **Users → Profile → Application Passwords** (WordPress 5.6+). WordPress offers it only over HTTPS, or on a site whose environment type is `local`.
2. The user exports it in their own shell. Never paste it into chat, and never write it to a file the pack creates:

   ```bash
   export WP_USER='editor-login'
   export WP_APP_PASSWORD='xxxx xxxx xxxx xxxx xxxx xxxx'
   export WP_URL='https://example.com'
   ```

3. Every command below uses the variables, so no secret appears in commands, logs, or reports. When echoing a command back to the user, keep `$WP_APP_PASSWORD` as written.

Check access and role (no secret in output):

```bash
curl -s -u "$WP_USER:$WP_APP_PASSWORD" "$WP_URL/wp-json/wp/v2/users/me?context=edit&_fields=slug,roles"
```

A 401 means a wrong password, a security plugin blocking Basic auth, or a host stripping the `Authorization` header. Report it; do not try other auth methods.

## Reads

```bash
# What the site exposes: namespaces reveal the SEO suite, WooCommerce, builders
curl -s "$WP_URL/wp-json/" | python3 -c 'import json,sys; print(json.load(sys.stdin)["namespaces"])'

# Posts and pages with raw fields (edit context needs auth)
curl -s -u "$WP_USER:$WP_APP_PASSWORD" "$WP_URL/wp-json/wp/v2/posts/81?context=edit&_fields=id,slug,status,modified,title,content,meta"
curl -s -u "$WP_USER:$WP_APP_PASSWORD" "$WP_URL/wp-json/wp/v2/pages?per_page=100&page=1&_fields=id,link,modified,title"

# Find the ID for a URL
curl -s "$WP_URL/wp-json/wp/v2/posts?slug=cf-widget-cleaning-guide&_fields=id,link"

# Terms
curl -s "$WP_URL/wp-json/wp/v2/categories?per_page=100&_fields=id,name,slug,count,description"

# WooCommerce, public Store API (no auth): name, descriptions, SKU, prices, images, categories
curl -s "$WP_URL/wp-json/wc/store/v1/products?per_page=100&page=1"
# wc/v3 needs auth (anonymous returns 401)
```

Paginate with `per_page` (max 100) and `page`; the `X-WP-TotalPages` response header gives the count.

`content.raw` for an Elementor, Bricks, or Divi page is not where the visible text lives (builder data is in meta that REST does not expose, or a shortcode string for Divi 4). Use the rendered page (`fetch.py`, `page_check.py`) for builder content at this level.

## SEO fields by suite

| Suite | Read | Write | Status |
|---|---|---|---|
| Yoast | `yoast_head_json` on public types (rendered, no auth) | `meta._yoast_wpseo_title`, `_yoast_wpseo_metadesc`, `_yoast_wpseo_focuskw` on `post` only, through `POST /wp/v2/posts/<id>` | Confirmed (matrix section 1) |
| Rank Math | `rankmath/v1/getHead?url=` only with Headless CMS Support on | `POST rankmath/v1/updateMeta` | Confirmed: write and revert of `rank_math_description` below |
| AIOSEO | `aioseo_head_json`, `aioseo_meta_data` | None through `wp/v2` | Confirmed |
| SEOPress | `meta._seopress_*` on every post type | Same meta through `wp/v2` | Confirmed |
| Slim SEO | `meta.slim_seo` on posts and pages | Same, authenticated | Confirmed |
| SureRank | `GET surerank/v1/post/seo-settings` (auth) | Same route | Confirmed |
| SiteSEO, TSF | None | None | Confirmed |

Rank Math write (tested on the probe site, then reverted):

```bash
# Dry run first: read the current value from the rendered page or getHead, show before/after, get approval
curl -s -u "$WP_USER:$WP_APP_PASSWORD" -X POST "$WP_URL/wp-json/rankmath/v1/updateMeta" \
  -H 'Content-Type: application/json' \
  -d '{"objectType":"post","objectID":81,"meta":{"rank_math_description":"New description."}}'
# Rollback: the same call with the previous value ("" restores the template)
```

Yoast write on a post:

```bash
curl -s -u "$WP_USER:$WP_APP_PASSWORD" -X POST "$WP_URL/wp-json/wp/v2/posts/81" \
  -H 'Content-Type: application/json' \
  -d '{"meta":{"_yoast_wpseo_metadesc":"New description."}}'
```

Read back by fetching the page (`page_check.py URL`) and, for Yoast, `yoast_head_json.description`. The write cycle in `shared/safety.md` (preflight, dry run, approval, apply once, read back, rollback note) applies unchanged.

## What REST cannot do in this pack

- Write builder content (Elementor, Bricks, Divi, Flatsome). Give the user the edit to make in the builder.
- Write AIOSEO, SiteSEO, or TSF SEO fields, Yoast fields on pages or products, or any suite's templates and settings. Produce the dry-run diff and name the screen in wp-admin.
- Write WooCommerce prices, stock, SKU, GTIN, attributes, or variations (never, at any level).
- Read leftover meta from inactive suites (`wp-migration-check` needs WP-CLI).

## Evidence

Authenticated read, Rank Math `updateMeta` write and revert, Store API read, and anonymous `wc/v3` 401 were run on the probe site (WordPress 7.1.3, Rank Math, WooCommerce 11.2.1) with a temporary Application Password that was deleted afterwards. Suite REST exposure: Verification Matrix section 1.
