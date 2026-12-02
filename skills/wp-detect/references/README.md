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
| `shared/full-audit.md` | Modes, gates, and the report contract for `wp-full-audit` |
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
| `migration-map.md` | Per-suite storage keys, the Yoast ↔ Rank Math key map, title variable syntax, and how to read `migration_check.php` results |
| `verification-matrix.md` | Phase 0 evidence: what was confirmed on a test site, what is Docs-only |

## Scripts

Mirrored to `skills/wp-detect/scripts/`. PHP scripts run with `wp eval-file` (locally or `wp --ssh=... eval-file - ... < script.php`) and print JSON between `-----BEGIN WP-SEO-GEO RESULT-----` markers.

| Script | Purpose |
|---|---|
| `fingerprint.py`, `detect.php`, `detect_url.py` | `wp-detect` fingerprint (WP-CLI or URL only) |
| `fetch.py` | Fetch a URL and summarize title, meta, canonical, robots, headings, JSON-LD, links (content or chrome) |
| `wsg.py` | Shared Python helpers: run a PHP script through WP-CLI, sitemap discovery, page records, crawling, link checks, findings |
| `preflight.py` | PREFLIGHT block from the live site: stack, environment, conflicts, backup plugins, blockers per write area (every write skill) |
| `safe_write.py` | The write runner for every skill: whitelisted write scripts, preflight, one dry-run table, caps across the change set, backup or staging confirmation, apply once with read-back, stop on first error, rollback file and replay (`shared/safety.md` section 0) |
| `wp_object.php` | Resolve URLs to posts and terms, list published inventory, read SEO-relevant WordPress settings |
| `seo_meta.php` | `get_seo_meta` / `set_seo_meta` for the eight suites |
| `builder_content.php` | `extract_structure` / `apply_text_edits` (`replace_text`, `set_heading_level`, `set_alt`, `set_inline_alt`, `add_link`) / rollback for Elementor, Bricks, Divi, Flatsome, blocks, classic |
| `woo_catalog.php` | WooCommerce products, categories, indexation and sitemap checks; short and category description writes |
| `crawl.py` | Site snapshot: robots.txt, sitemap, page sample, and with `--wp` object IDs, stored SEO meta, settings, inventory. Input for the audit scripts and a drift baseline |
| `site_audit.py` | Technical audit findings from a snapshot plus live probes (`wp-seo-audit`) |
| `page_check.py` | One-URL on-page checks with stored meta, builder, and product layers (`wp-seo-page`) |
| `meta_audit.py` | Title and description audit, stored versus template, low click-through from a Search Console export (`wp-meta-optimizer`) |
| `schema_check.py` | JSON-LD entities, emitters, required and recommended properties, duplicates (`wp-schema`) |
| `keyword_map.py` | Keyword clusters mapped to existing URLs, gaps, cannibalization, striking distance (`wp-keyword-research`) |
| `content_brief.py` | Refresh brief: outline, staleness, query coverage, competitor gaps, edit path (`wp-content-refresh`) |
| `link_graph.py` | Internal link graph, orphans, depth, broken links, `add_link` suggestions (`wp-internal-links`) |
| `sitemap_check.py` | Sitemap and robots.txt sources, rules, coverage, sampled URL validity (`wp-sitemap-robots`) |
| `drift.py` | Baseline, check, and compare snapshots (`wp-seo-drift`) |
| `shop_audit.py` | WooCommerce catalog content, product and category meta sources, Product schema sample, catalog indexation, facets, pagination, shop versus category (`wp-ecommerce-seo`) |
| `migration_check.php` | Leftover data from every SEO suite compared with the active one (`wp-migration-check`) |
| `suite_settings.php` | Read and change the active suite's robots.txt editor and llms.txt generator: one change set, dry run, read-back, rollback (`wp-ai-crawlers`, `wp-sitemap-robots`, `wp-llmstxt`) |
| `ai_crawlers.py` | AI crawler access per bot: robots.txt group (RFC 9309), page directives, user-agent probe, Cloudflare managed robots, policy drafts (`wp-ai-crawlers`) |
| `citability.py` | Passage citability scores on rendered, builder-aware content with edit paths; product zones scored separately; draft mode (`wp-geo-citability`) |
| `llmstxt.py` | llms.txt check (format, serving, links, generator ownership) and a draft from WordPress data or the sitemap (`wp-llmstxt`) |
| `geo_audit.py` | Weighted GEO readiness score over measured categories, orchestrating the GEO scripts (`wp-geo-audit`) |
| `geo_panel.py` | Prompt panel, CSV import of observed answers, share of citation, trend, AI-referral classification (`wp-geo-measurement`) |
| `full_audit.py` | Runs the pack's read-only checks and writes one markdown report plus a JSON queue with a mode gate on every item (`wp-full-audit`) |
| `mcp_server.py` | stdio MCP server; tool `wp_seo_geo_audit` runs `full_audit.py` |
| `sync_references.py` | Mirror `references/` and `scripts/` into `skills/wp-detect/` |

Every factual claim about a plugin, builder, or theme links to its section in [`verification-matrix.md`](verification-matrix.md). A claim marked Docs-only there stays Docs-only in the adapter.
