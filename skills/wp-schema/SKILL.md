---
name: wp-schema
description: >
  Audits, fixes, and extends JSON-LD structured data on WordPress without creating a second graph. Finds which system
  emits each entity (SEO suite, WooCommerce, theme microdata, builder widget, other plugin), duplicate Product,
  Organization, Article, and BreadcrumbList nodes, invalid JSON, missing required and recommended properties for
  Google rich results, broken @id references, and retired types (HowTo, most FAQ). Extends the owner's graph through
  its supported filter or settings: Yoast SEO, Rank Math, AIOSEO, SiteSEO, SureRank, SEOPress, The SEO Framework,
  Slim SEO, and WooCommerce Product. Covers Organization, LocalBusiness, Article author, Product, FAQPage from visible
  builder content, and sameAs. Use when the user asks to "add schema", "fix structured data errors", "duplicate
  Product schema", "add FAQ schema", "LocalBusiness schema", or "rich results not showing".
license: Apache-2.0
---

# wp-schema

One owner per entity type. This skill finds the owner, checks what it prints, and fills gaps through that owner's settings or filter. It never pastes a second JSON-LD block next to an existing graph.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

1. Run `wp-detect`. Its fingerprint names `seo.schema_owner`, `woocommerce.product_schema_owner`, `theme.schema`, and conflicts `multiple-product-schema`, `theme-schema-duplicate`, `no-product-schema`, `builder-seo-output`.
2. Load `shared/safety.md`, `shared/output.md`, the suite adapter (its **Schema** section names the script marker and the extension filter), `plugins/woocommerce.md` (**Product schema owner**), the theme adapter (schema switch), and `schema-templates/README.md`.

## 2. Check

```bash
S=../wp-detect/scripts
python3 $S/schema_check.py https://example.com/                 # home: Organization, WebSite
python3 $S/schema_check.py https://example.com/a-post/          # Article, author, BreadcrumbList
python3 $S/schema_check.py https://example.com/product/x/       # Product, Offer
python3 $S/schema_check.py URL --json                           # include the raw blocks
wp eval-file $S/builder_content.php extract <id>                # FAQ-like blocks for FAQPage (faq list)
```

Check one URL per template (home, post, page, product, product category, service or location page). Site-wide counts come from `site_audit.py` (`schema-duplicate`, `jsonld-invalid`).

## 3. Interpret

| `schema_check.py` code | Meaning | Fix |
|---|---|---|
| `invalid-json` | A block does not parse; search engines ignore it | The emitter named in `blocks` (usually a theme or snippet) |
| `duplicate-entity` | The same singleton type (Product, Organization, WebSite, BreadcrumbList, Article, FAQPage, LocalBusiness) from two systems | Keep the fingerprint owner; turn the other off with the switch in its adapter. Product duplicates are high severity |
| `duplicate-entity-same` | One emitter prints the type twice | Settings of that emitter |
| `microdata` | Theme `itemtype` markup next to JSON-LD | Theme schema switch (theme adapter). Never edit theme files |
| `required` | Google won't show the rich result | Fill through the owner (settings or filter); never invent values |
| `recommended` | Eligible, but less complete | Fill when the data is true and visible on the page |
| `availability` | Offer availability not a schema.org URL | Product owner |
| `breadcrumb-position`, `breadcrumb-item` | Broken BreadcrumbList | Suite breadcrumb settings; WooCommerce breadcrumbs duplicate the suite's under Yoast, TSF, and Slim SEO |
| `dangling-id` | A reference to an `@id` not on the page | Usually a filter that removed a node; fix the filter |
| `faq-eligibility` | FAQ rich results are limited to well-known government and health sites (Google, Aug 2023) | FAQPage is still valid markup for answer engines; do not promise a rich result |
| `howto-retired` | HowTo rich results were removed (Google, Sept 2023) | Keep only if the owner emits it for free; do not add it |

Rich-result rules come from Google Search Central documentation and are Docs-only in this pack. Recommend Google's Rich Results Test for the final verdict.

## 4. Decide the fix

| Need | Path |
|---|---|
| Organization or Person name, logo, social profiles | Suite settings first (Yoast prints Organization only when a company name **and** logo are set: `evals/verify/results/schema-snippets.txt`). `sameAs` beyond what settings allow: owner filter |
| LocalBusiness | Suite local module if the plan has it (adapter **Free versus paid**); otherwise extend the Organization node through the filter with `schema-templates/local-business.json` as the field list |
| Article author (E-E-A-T) | WordPress user profile (name, bio, website) feeds every suite's Person node; extra `sameAs` or `jobTitle` through the filter |
| Product fields (brand, GTIN, reviews) | The Product owner. WooCommerce data (GTIN, brand, price, stock) is read-only for this pack: recommend the change in WooCommerce. Rank Math owner: its Product settings or `rank_math/json_ld` |
| FAQPage | From questions and answers that are visible on the page (`extract` → `faq`). Yoast and Rank Math FAQ blocks emit it themselves; for builder accordions, add a node through the filter with the exact visible text |
| Remove a duplicate | Turn off the non-owner (theme schema switch, WooCommerce structured data only when a suite owns Product and the user agrees). Never remove the owner's node with a filter |

### Filter pattern

Snippets go in a child theme's `functions.php`, a must-use plugin the user creates, or the user's snippet manager. Never in parent theme or plugin files. Both patterns below were tested on the probe site (`evals/verify/schema-snippet-test.sh`):

```php
// Rank Math: rank_math/json_ld receives the graph keyed by node name.
add_filter( 'rank_math/json_ld', function ( $data, $jsonld ) {
	foreach ( $data as $key => $node ) {
		if ( is_array( $node ) && isset( $node['@type'] ) && array_intersect( (array) $node['@type'], array( 'Organization', 'LocalBusiness' ) ) ) {
			$data[ $key ]['sameAs'] = array_values( array_unique( array_merge( (array) ( $node['sameAs'] ?? array() ), array( 'https://www.linkedin.com/company/example' ) ) ) );
		}
	}
	return $data;
}, 99, 2 );

// Yoast: wpseo_schema_graph receives the final @graph list.
add_filter( 'wpseo_schema_graph', function ( $graph, $context ) {
	foreach ( $graph as $i => $node ) {
		if ( isset( $node['@type'] ) && array_intersect( (array) $node['@type'], array( 'Organization', 'LocalBusiness' ) ) ) {
			$graph[ $i ]['sameAs'] = array_values( array_unique( array_merge( (array) ( $node['sameAs'] ?? array() ), array( 'https://www.linkedin.com/company/example' ) ) ) );
		}
	}
	return $graph;
}, 10, 2 );
```

A FAQPage node is added the same way (`$data['faq'] = [...]` for Rank Math, `$graph[] = [...]` for Yoast), only on the post it belongs to, with an `@id` of `<permalink>#faq`. Other suites use the filter in their adapter: AIOSEO `aioseo_schema_output`, TSF `the_seo_framework_schema_graph_data`, Slim SEO `slim_seo_schema_graph`, SureRank `surerank_set_schema`, SiteSEO `siteseo_social_graph_json_ld`, SEOPress `seopress_schemas_*` (Confirmed in source, not exercised by a test snippet).

## 5. Apply

Schema snippets are code, so the write cycle is:

1. Preflight (`shared/safety.md`), including backup or staging confirmation.
2. Dry run: the before graph (`schema_check.py --json`), the snippet, and the expected after graph.
3. The user installs the snippet (or approves a settings change, one change set).
4. Read back: `schema_check.py` on the same URLs; no new `duplicate-entity`, `required`, or `invalid-json`, and the intended property present.
5. Rollback: remove the snippet or restore the setting; say which.

## Rules

- Values come from visible page content or user-supplied facts. Unknown values stay out; never fill with placeholders.
- No second Product owner, ever. If SureRank (free) removed Product, the user decides who owns it before anything is added.
- Do not add review or rating markup for reviews the page does not show.
- Do not write `rank_math_schema_*` meta or other stored schema directly in v1.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/implement/serp-markup-builder/SKILL.md` (schema mode; commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0), nowork-studio/notfair-plugin `schema-markup-generator` and `local-seo` (MIT, Copyright (c) 2026 Toprank Contributors), and zubair-trabzada/geo-seo-claude `geo-schema` and its `schema/*.json` templates (MIT, Copyright (c) 2026 Zubair Trabzada). Changes: rewritten for WordPress; kept rich-result eligibility checks, "only visible facts" rule, HowTo and FAQ deprecation notes, and the template field lists; replaced "paste a JSON-LD block" with extending the detected owner's graph through tested filters; added emitter attribution, duplicate-owner resolution, WooCommerce Product ownership, and builder FAQ extraction.
