# Fingerprint contract

`wp-detect` produces one JSON object. Every other skill reads it instead of re-detecting. Save it as `.wp-seo-geo/fingerprint-<host>.json`; reuse it for the rest of the session unless the user changes plugins or themes.

Producers:

- `scripts/detect.php` via `wp eval-file` (access level `wp-cli`): authoritative.
- `scripts/detect_url.py` (access levels `url` and `rest`): inferred from public output. Every field it cannot confirm is `null` and listed in `unknown`.

## Shape

```json
{
  "schema_version": 1,
  "generated_at": "2026-10-15T14:02:11Z",
  "source": "wp-cli | rest | url",
  "site": {
    "home": "https://example.com",
    "environment": "production | staging | development | local | unknown",
    "wp_version": "7.1.3",
    "php_version": "8.4.2",
    "multisite": false,
    "blog_public": true,
    "permalinks": "/%postname%/"
  },
  "seo": {
    "adapter": "yoast | rankmath | aioseo | siteseo | surerank | seopress | seo-framework | slim-seo | generic | none",
    "plugin": "seo-by-rank-math/rank-math.php",
    "name": "Rank Math",
    "version": "1.0.280",
    "state": "active | not-configured",
    "pro": [{ "plugin": "seo-by-rank-math-pro/rank-math-pro.php", "version": "3.0.90" }],
    "others": [],
    "sitemap": { "owner": "rankmath", "url": "/sitemap_index.xml", "status": 200 },
    "robots_txt": { "physical": false },
    "llms_txt": { "physical": false, "status": 404 },
    "redirects": { "owner": "rankmath | redirection | none | unknown" }
  },
  "woocommerce": {
    "active": true,
    "version": "11.2.1",
    "coming_soon": false,
    "pages": { "shop": 8, "cart": 9, "checkout": 10, "myaccount": 11 },
    "product_count": 4,
    "product_schema_owner": "woocommerce | rankmath | yoast | aioseo | seopress | siteseo | surerank | none | unknown",
    "product_schema_evidence": "rendered | rule",
    "product_schema_blocks": 1,
    "addons": ["wpseo-woocommerce/wpseo-woocommerce.php"]
  },
  "builders": {
    "active": ["elementor"],
    "versions": { "elementor": "4.3.5", "elementor-pro": null },
    "usage": { "elementor": 12, "bricks": 0, "divi4": 0, "divi5": 0, "flatsome": 0, "blocks": 30, "classic": 4 },
    "seo_output": { "bricks": null, "divi": null }
  },
  "theme": {
    "adapter": "hello-elementor | astra | generatepress | kadence | oceanwp | blocksy | neve | flatsome | block-themes | divi | bricks | generic",
    "stylesheet": "hello-child",
    "template": "hello-elementor",
    "name": "Hello Elementor",
    "version": "3.5.1",
    "child": true,
    "block_theme": false,
    "schema": { "emits": "microdata | json-ld | none | unknown", "switch": "astra_schema_enabled", "enabled": true },
    "breadcrumbs": { "source": "theme | seo-plugin | none | unknown", "setting": "breadcrumb_engine", "value": "rankmath" },
    "notes": []
  },
  "other": {
    "cache": ["litespeed-cache"],
    "redirects": ["redirection"],
    "multilingual": [],
    "llms_txt_plugins": []
  },
  "conflicts": [
    { "code": "multiple-seo-suites", "severity": "critical", "blocks": ["seo-writes", "schema-writes"], "detail": "Yoast SEO and Rank Math are both active" }
  ],
  "writes": { "seo": true, "schema": true, "content": true, "robots": true, "redirects": true },
  "unknown": []
}
```

## Field rules

- **`seo.adapter`** picks `../plugins/<adapter>.md` (`seo-framework` maps to `seo-framework.md`). `none` means no suite is active; skills report core output and recommend nothing plugin-specific until the user picks a suite. `generic` means an SEO suite outside the first-class set is active.
- **`seo.state = not-configured`** is Rank Math only: active but `\RankMath\Helper::is_invalid_registration()` is true, so it prints nothing on the frontend.
- **`seo.others`** lists every other active SEO suite (first-class or generic). Non-empty means a `multiple-seo-suites` conflict.
- **Leftover tables are ignored.** Detection uses active plugins, never the presence of `wp_yoast_*`, `wp_rank_math_*`, `wp_aioseo_*` tables.
- **`woocommerce.product_schema_owner`** comes from the rendered product page when one can be fetched (`evidence: rendered`), else from the rule table in `../plugins/woocommerce.md` (`evidence: rule`). `none` means no Product JSON-LD is emitted (SureRank free removes WooCommerce's and adds none).
- **`builders.usage`** counts published posts of any public type by storage format, so skills know which builder adapter a given post needs. A post's own format always wins over the site-level list.
- **`theme.adapter`** picks `../themes/<adapter>.md`, except `divi` and `bricks`, which pick `../builders/divi.md` and `../builders/bricks.md`. Bundled block themes (Twenty Twenty-Two to Twenty Twenty-Five) map to `block-themes`. Hello Biz maps to `hello-elementor`.
- **`writes`** is computed from conflicts. A skill must not write in a category set to `false`.

## Conflict codes

| Code | Severity | Blocks | When |
|---|---|---|---|
| `multiple-seo-suites` | critical | seo-writes, schema-writes | More than one SEO suite active |
| `unknown-seo-suite` | high | seo-writes, schema-writes | `seo.adapter = generic` |
| `seo-suite-not-configured` | high | seo-writes | Rank Math active but not configured |
| `yoast-indexables-off` | medium | none | Yoast active and its indexables are not saved (non-production environment). Writes still work; skills must re-fetch the page before calling a write rendered |
| `search-engines-discouraged` | critical | none | `blog_public = 0` and environment is not local/development/staging |
| `woocommerce-coming-soon` | critical | none | WooCommerce coming soon mode on, environment not local |
| `multiple-product-schema` | high | schema-writes | More than one JSON-LD block contains Product, or theme microdata Product next to JSON-LD Product |
| `no-product-schema` | medium | none | WooCommerce active, no Product JSON-LD rendered |
| `theme-schema-duplicate` | medium | schema-writes | Theme emits schema (microdata or JSON-LD) while an SEO suite also emits a graph |
| `theme-seo-output` | high | none | The theme prints SEO meta (Hello Elementor's excerpt meta description) while an SEO suite also prints it: two descriptions on the page |
| `builder-seo-output` | high | seo-writes | Bricks SEO/OG output or Divi SEO options enabled while an SEO suite is active |
| `physical-robots-txt` | medium | robots-writes | A physical `robots.txt` exists while the suite edits a virtual one (the file wins) |
| `multiple-redirect-owners` | medium | redirect-writes | Suite redirect module and a standalone redirect plugin both active |

Skills add their own findings; only `wp-detect` sets these codes.
