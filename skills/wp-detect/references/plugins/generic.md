# Generic SEO fallback

Used when `wp-detect` reports `seo.adapter` = `generic` (an SEO suite without an adapter: Squirrly, SmartCrawl, SEO SIMPLE PACK, Premium SEO Pack, and similar) or `none` (no suite at all). Implements the read half of [contract.md](contract.md) from rendered output only.

## Detect

`wp-detect` records the plugin slug, name, and version in `seo.plugin`, `seo.name`, and `seo.version`, and raises `unknown-seo-suite`. From a URL, a suite without a known signature looks like "no suite"; say "SEO suite unknown from public output", never "no SEO plugin".

## Read

| Contract operation | Generic behaviour |
|---|---|
| `get_seo_meta` | Not available. Report rendered title, description, canonical, robots, Open Graph from `scripts/fetch.py URL --json`, labelled "rendered". Do not guess meta keys |
| `get_schema` | Rendered JSON-LD types and emitters from `fetch.py`. A plain block with Product is attributed to WooCommerce core unless there is clear evidence otherwise |
| `get_robots` | Rendered robots meta, plus robots.txt as served |
| Sitemap | Try `/sitemap_index.xml`, `/sitemap.xml`, `/sitemaps.xml`, `/wp-sitemap.xml`, and the `Sitemap:` lines in robots.txt. Report which answered |

## Write

None. `set_seo_meta` refuses (`seo_meta.php` exits with an error). Give the user the exact values to enter in their suite's UI, as a table of URL, field, current rendered value, and proposed value.

## No suite at all (`adapter: none`)

WordPress core then prints a canonical on singular URLs only, no meta description, and no JSON-LD (Confirmed baseline). Core serves `/wp-sitemap.xml`, and `/sitemap.xml` redirects to it. The virtual robots.txt lists `Sitemap: /wp-sitemap.xml`.

Findings on a site with no suite are about the missing layer, not individual pages: recommend choosing one suite before page-level meta work. Do not propose installing a specific plugin unless the user asks for a recommendation.

## Conflicts

If the generic suite's rendered output overlaps a first-class suite's (two titles, two canonicals, two schema graphs), `multiple-seo-suites` applies: stop and report.

## Never

- Invent meta keys or option names for a suite without an adapter.
- Treat "not visible in public output" as "not present".
