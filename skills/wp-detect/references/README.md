# References

Shared library for every skill in the pack. This folder is the source of truth. `scripts/sync_references.py` mirrors it into `skills/wp-detect/references/` so it ships with `npx skills add`. Edit files here, never the mirror.

Skills cite these files as `../wp-detect/references/<path>`.

## Load order

After `wp-detect` returns its fingerprint, a skill loads, in order:

1. `shared/safety.md` and `shared/output.md` (always).
2. `shared/access-levels.md` when it needs to choose how to read or write.
3. The SEO suite adapter named by `fingerprint.seo.adapter`: `plugins/<adapter>.md`. It implements `plugins/contract.md`.
4. `plugins/woocommerce.md` when `fingerprint.woocommerce.active` is true.
5. The builder adapter for the post being touched: `builders/<builder>.md`. It implements the contract in `builders/contract.md`.
6. The theme adapter named by `fingerprint.theme.adapter`: `themes/<adapter>.md`. It implements `themes/contract.md`.
7. Task recipes: `wp-cli-recipes.md`, `rest-api-recipes.md`, `schema-templates/`.

Load only what the task needs. A URL-only audit never needs the write sections.

## Index

| Path | Purpose |
|---|---|
| `shared/safety.md` | Read-only default, preflight, dry-run, rollback, batch caps, forbidden writes |
| `shared/output.md` | Report shape, evidence rules, "missing data is not zero", credential redaction |
| `shared/access-levels.md` | URL only, WP-CLI, REST: what each level can read and write |
| `shared/fingerprint.md` | The `wp-detect` JSON contract every skill consumes |
| `plugins/contract.md` | `get_seo_meta`, `set_seo_meta`, `get_schema`, `get_robots` and the rest of the suite interface |
| `plugins/{yoast,rankmath,aioseo,siteseo,surerank,seopress,seo-framework,slim-seo}.md` | Per-suite deltas |
| `plugins/generic.md` | Any other SEO suite: read rendered output only, no writes |
| `plugins/woocommerce.md` | Product and catalog adapter |
| `builders/contract.md` | `extract_structure`, `apply_text_edits` |
| `builders/{elementor,bricks,divi}.md` | Builder storage and safe edit paths |
| `builders/core.md` | Block editor and classic content (no builder) |
| `themes/contract.md` | Theme detect, schema, breadcrumbs, snippet placement |
| `themes/{hello-elementor,astra,generatepress,kadence,oceanwp,blocksy,neve,flatsome,block-themes}.md` | Per-theme deltas |
| `themes/generic.md` | Any other theme |
| `wp-cli-recipes.md` | Copy-paste WP-CLI reads and guarded writes |
| `rest-api-recipes.md` | REST reads and writes with an Application Password |
| `schema-templates/` | JSON-LD templates |
| `verification-matrix.md` | Phase 0 evidence: what was confirmed on a test site, what is Docs-only |

## Scripts

Mirrored to `skills/wp-detect/scripts/`. PHP scripts run with `wp eval-file` (locally or `wp --ssh=... eval-file - ... < script.php`) and print JSON between `-----BEGIN WP-SEO-GEO RESULT-----` markers.

| Script | Purpose |
|---|---|
| `fingerprint.py`, `detect.php`, `detect_url.py` | `wp-detect` fingerprint (WP-CLI or URL only) |
| `fetch.py` | Fetch a URL and summarize title, meta, canonical, robots, headings, JSON-LD |
| `seo_meta.php` | `get_seo_meta` / `set_seo_meta` for the eight suites |
| `builder_content.php` | `extract_structure` / `apply_text_edits` / rollback for Elementor, Bricks, Divi, Flatsome, blocks, classic |
| `woo_catalog.php` | WooCommerce products, categories, indexation and sitemap checks; short and category description writes |
| `sync_references.py` | Mirror `references/` and `scripts/` into `skills/wp-detect/` |

Every factual claim about a plugin, builder, or theme links to its section in [`verification-matrix.md`](verification-matrix.md). A claim marked Docs-only there stays Docs-only in the adapter.
