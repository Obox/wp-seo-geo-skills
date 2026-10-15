# SEO suite contract

Every first-class suite file in this folder answers the same questions in the same order. Skills call the contract, then read the suite file for the delta. If two suites are active, stop: `multiple-seo-suites` blocks every adapter read and write (see `../shared/fingerprint.md`).

Suites with an adapter: [Yoast SEO](yoast.md), [Rank Math](rankmath.md), [All in One SEO](aioseo.md), [SiteSEO](siteseo.md), [SureRank](surerank.md), [SEOPress](seopress.md), [The SEO Framework](seo-framework.md), [Slim SEO](slim-seo.md). Everything else uses [generic.md](generic.md).

## The four operations

| Operation | What it returns | How |
|---|---|---|
| `get_seo_meta(target)` | Stored title, description, canonical, noindex, nofollow, focus keyword, and social fields for a post, page, product, or term | WP-CLI: `scripts/seo_meta.php get`. REST: the suite file's REST row. URL only: not available, say so and fall back to rendered values |
| `set_seo_meta(target, fields)` | Dry-run table, then (after approval) applied values, read-back, rollback command | WP-CLI: `scripts/seo_meta.php set ... [apply]`. REST only where the suite file lists a write route |
| `get_schema(url)` | JSON-LD types, emitter, and which system owns Product | `scripts/fetch.py URL --json` (`jsonld`, `jsonld_data`), plus `woocommerce.product_schema_owner` from the fingerprint |
| `get_robots(target)` | Rendered robots meta, stored override, template default, robots.txt source | Rendered: `fetch.py`. Stored: `seo_meta.php get`. Template default: the suite file's "Templates" section. robots.txt: fingerprint `seo.robots_txt` |

Stored and rendered are different facts. Report both when they disagree; never report one as the other (`../shared/output.md`).

## `scripts/seo_meta.php`

One WP-CLI script implements `get_seo_meta` and `set_seo_meta` for all eight suites. It reads the active suite from its version constant, so a white-labelled or renamed plugin is still recognized. In an installed pack the path is `../wp-detect/scripts/seo_meta.php` from any skill folder.

```bash
# read (any number of IDs, comma-separated)
wp eval-file scripts/seo_meta.php get post 42,43
wp eval-file scripts/seo_meta.php get term 17

# dry run (default): prints before/after rows, writes nothing
wp eval-file scripts/seo_meta.php set post 42 title="Blue Widgets | Acme" description="..." noindex=false

# write after approval, then read back
wp eval-file scripts/seo_meta.php set post 42 title="Blue Widgets | Acme" apply

# remote
wp --ssh=user@host/path/to/wp eval-file - set post 42 title="..." < scripts/seo_meta.php
```

Output is JSON between `-----BEGIN WP-SEO-GEO RESULT-----` and `-----END WP-SEO-GEO RESULT-----` (Elementor and other plugins can print notices around it).

| Field | Meaning | Values |
|---|---|---|
| `title`, `description`, `canonical` | Per-object override | Text. Empty (`title=`) clears the override so the suite's template applies again |
| `noindex`, `nofollow` | Per-object robots override | `true`, `false` (force index/follow where the suite can store it), `default` (follow the template) |
| `focus_keyword` | Suite's focus keyphrase field | Text. Only suites that have one |
| `og_title`, `og_description`, `twitter_title`, `twitter_description` | Social overrides | Text. Yoast, AIOSEO, and SEOPress posts only (verified keys) |

Rules the script enforces:

- Refuses when zero, unknown, or more than one suite is active.
- Refuses fields the suite cannot store for that object type and lists what it can.
- Batch cap: 25 posts or terms, 10 when any target is a product or product category.
- Refuses `product_variation` targets. Variations canonicalize to the parent product.
- Stops on the first read-back mismatch. Robots read-back checks the effective directive: several suites cannot store "force index", so `false` and `default` read back alike.
- Prints a rollback command per target with the previous values.
- Yoast on a non-production environment: prints a warning (see [yoast.md](yoast.md)).

The script does not touch title templates, sitemaps, robots.txt, schema settings, or redirects. Those are settings changes: one change set per approval, written through the suite's own UI or the path the suite file documents.

## What each suite file contains

1. **Detect.** Plugin slug, version constant, pro add-on slug or constant, and how the fingerprint reports it.
2. **Read and write map.** Exact keys for posts and terms, the safe write path, and any table or cache that must be refreshed. REST and WP-CLI paths.
3. **Templates.** Option name, keys for posts, pages, products, and product categories, and the variables. Templates are where most "missing title" findings really live.
4. **Schema.** What the free suite emits, the extension filter, the JSON-LD script marker, and the Product-schema owner when WooCommerce is active.
5. **Sitemap.** URL, cache, how to include or exclude a post type, and how core `wp-sitemap.xml` comes back if the suite's sitemap is turned off.
6. **robots.txt.** Where the editor stores rules, or "no editor".
7. **Redirects.** Module, storage, free or pro.
8. **Free versus paid.** Fields skills must skip when the add-on is not active.
9. **Defaults that surprise.** Behaviour a skill would otherwise report as a bug.
10. **Never.** Suite-specific things not to do, on top of `../shared/safety.md`.
11. **Evidence.** Verification Matrix sections and result files.

## Status labels

Every claim carries the matrix status. Confirmed means it was observed on the probe site with the tested version. Docs-only means it comes from vendor documentation and was not exercised; skills must say so when they rely on it. Unresolved means the probe saw conflicting behaviour; skills must not assert it.

## Tested versions

WordPress 7.1.3, PHP 8.4, WooCommerce 11.2.1. Yoast SEO 28.7, Rank Math 1.0.280, All in One SEO 5.0.3, SiteSEO 1.4.2, SureRank 1.10.2, SEOPress 10.3, The SEO Framework 5.2.0, Slim SEO 4.11.3. All free editions. Round-trip evidence: `evals/verify/results/seo-meta-roundtrip.txt` (`evals/verify/seo-meta-test.sh`).
