# Verification Matrix

Phase 0 evidence for every row in plan section 8. Adapters link back to the row that backs each claim. A claim without a row here is not allowed in an adapter.

## Status legend

| Status | Meaning |
|---|---|
| **Confirmed** | Observed on the test site with the version listed below. Evidence file linked. |
| **Docs-only** | Taken from current vendor developer docs. Not run on a test site (usually a paid product). Adapters must say "per vendor docs" and keep writes read-only or dry-run until confirmed. |
| **Unresolved** | Observed but not explained. Adapters must not rely on it. |
| **Unsupported** | The feature does not exist in the free version. Skills skip it. |

## Test environment

- WordPress 7.1.3, PHP 8.4, SQLite (sqlite-database-integration drop-in), `php -S` with [`evals/fixtures/router.php`](../evals/fixtures/router.php). Permalinks `/%postname%/`.
- Tested on 2026-10-15.
- Probe scripts: [`evals/verify/`](../evals/verify/). Raw results: [`evals/verify/results/`](../evals/verify/results/).

| Component | Version tested |
|---|---|
| Yoast SEO (`wordpress-seo`) | 28.7 |
| Rank Math (`seo-by-rank-math`) | 1.0.280 |
| All in One SEO (`all-in-one-seo-pack`) | 5.0.3 |
| SiteSEO (`siteseo`) | 1.4.2 |
| SureRank (`surerank`) | 1.10.2 |
| SEOPress (`wp-seopress`) | 10.3 |
| The SEO Framework (`autodescription`) | 5.2.0 |
| Slim SEO (`slim-seo`) | 4.11.3 |
| WooCommerce | 11.2.1 |
| Elementor | 4.3.5 |
| Astra / Blocksy / GeneratePress / Hello Elementor / Kadence / Neve / OceanWP / Twenty Twenty-Five | 4.14.1 / 2.1.59 / 3.6.1 / 3.5.1 / 1.5.2 / 4.2.16 / 4.2.7 / 1.5 |

Not installable on the test site (paid): Bricks, Divi 4 and Divi 5, Flatsome and UX Builder, Elementor Pro, Yoast SEO Premium, Yoast WooCommerce SEO, Rank Math Pro, AIOSEO Pro, SEOPress Pro, SiteSEO Pro, SureRank Pro, Astra Pro, GP Premium, Kadence Pro, Blocksy Pro, OceanWP extensions. Every claim about these is **Docs-only**.

### Probe scripts

| Script | What it records |
|---|---|
| `probe-registered.php` | Active plugins, registered SEO post and term meta and REST exposure, custom tables, core sitemap state |
| `probe-frontend.py` | Title count, title, description, robots, canonical, OG title, X-Robots-Tag, JSON-LD types and classes, XML locs, robots.txt |
| `write-test.php` | Writes `WTEST` values to a suite's documented post meta keys, then the frontend probe reads them back |
| `term-write-test.php` | Same for `product_cat` term 17 |
| `probe-shop.py` | Product JSON-LD, robots, canonical on 11 shop URLs, and product URLs in each sitemap index |
| `elementor-test.php` | Saves an Elementor page through the Document API |
| `probe-theme.py` | H1s, microdata itemtypes, JSON-LD, breadcrumb markup |

---

## 1. SEO plugin contract

Evidence: `results/<slug>.registered.json`, `results/<slug>.frontend.json`, `results/<slug>.write.json`. Baseline without a suite: `results/none.*`.

### Baseline (no SEO suite) — Confirmed

- Core prints a canonical on singular URLs only. No meta description, no JSON-LD.
- Virtual robots.txt lists `Sitemap: /wp-sitemap.xml`. `/sitemap.xml` redirects to `/wp-sitemap.xml`.

### Per-suite post meta — Confirmed

A "direct write honored" means `update_post_meta` with the key below changed the rendered output with no other step.

| Suite | Title / description keys | Canonical / robots keys | Focus keyword | Direct write honored | REST exposure (`wp/v2`) |
|---|---|---|---|---|---|
| Yoast | `_yoast_wpseo_title`, `_yoast_wpseo_metadesc` | `_yoast_wpseo_canonical`, `_yoast_wpseo_meta-robots-noindex` (`1` = noindex), `_yoast_wpseo_meta-robots-nofollow`, `_yoast_wpseo_meta-robots-adv` | `_yoast_wpseo_focuskw` | Yes (posts) | Read-only `yoast_head` and `yoast_head_json` on every post type. Meta `title`, `metadesc`, `focuskw` registered on `post` only |
| Rank Math | `rank_math_title`, `rank_math_description` | `rank_math_canonical_url`, `rank_math_robots` (array, e.g. `['noindex','follow']`) | `rank_math_focus_keyword` | Yes | None in `wp/v2`. `rankmath/v1/updateMeta` (POST, auth). `rankmath/v1/getHead` exists only when Headless CMS Support is enabled |
| AIOSEO | Table `wp_aioseo_posts`: `title`, `description` | Same table: `canonical_url`, `robots_default`, `robots_noindex`, ... | Same table: `focus_keyword` (5.x; legacy rows in `keyphrases` JSON are copied across on load) | **No** for `_aioseo_*` postmeta. Use the model (see section 2) | Read-only `aioseo_head`, `aioseo_head_json`, `aioseo_meta_data`, `aioseo_breadcrumb*` fields |
| SiteSEO | `_siteseo_titles_title`, `_siteseo_titles_desc` | `_siteseo_robots_canonical`, `_siteseo_robots_index` (`yes` = noindex), `_siteseo_robots_follow` | None in free | Yes | None |
| SureRank | Array `surerank_settings_general` (`page_title`, `page_description`, `canonical_url`, ...) | `surerank_settings_post_no_index` (`yes`), `_post_no_follow`, `_post_no_archive` | None in free | **No** for the general fields (noindex key is honored). Use `\SureRank\Inc\API\Post::update_post_meta_common()` | `surerank/v1/post/seo-settings` (auth) |
| SEOPress | `_seopress_titles_title`, `_seopress_titles_desc` | `_seopress_robots_canonical`, `_seopress_robots_index` (`yes` = noindex), `_seopress_robots_follow` | `_seopress_analysis_target_kw` | Yes | All `_seopress_*` meta registered on every post type. Also `seopress/v1/posts/{id}`, `seopress/v1/posts/by-url` |
| The SEO Framework | `_genesis_title`, `_genesis_description` | `_genesis_canonical_uri`, `_genesis_noindex`, `_genesis_nofollow`, `_genesis_noarchive` | None | Yes. Title gets ` - Site` appended unless the "remove blogname" option is set | None |
| Slim SEO | Array `slim_seo` (`title`, `description`) | Same array: `canonical`, `noindex` | None | Yes | `slim_seo` registered only during `rest_api_init`. Namespaces `slim-seo`, `slim-seo-redirection` |

Social keys (Confirmed via registration probe): Yoast `_yoast_wpseo_opengraph-*`, `_yoast_wpseo_twitter-*`. Rank Math `rank_math_facebook_*`, `rank_math_twitter_*`. SiteSEO `_siteseo_social_*`. SEOPress `_seopress_social_*`. TSF `_open_graph_*`, `_twitter_*`, `_social_image_*`. SureRank `surerank_settings_social`. Slim SEO stores social image and description inside `slim_seo`.

**Canonical on noindexed pages** — Confirmed: Yoast, Rank Math, SEOPress, Slim SEO omit it. SiteSEO and TSF keep it. Skills must not flag a missing canonical on a noindexed URL as a bug for the first group.

**Empty archives** — Confirmed: SureRank, TSF, Slim SEO noindex empty archives by default.

**SiteSEO scope** — Confirmed full suite: titles, descriptions, canonical, robots, social, sitemaps, redirects, robots.txt. Same layout as SEOPress. It stays first-class (`plugins/siteseo.md`).

### Sitemap and robots.txt — Confirmed

| Suite | Sitemap URL | Core `wp-sitemap.xml` | robots.txt |
|---|---|---|---|
| None | `/wp-sitemap.xml` | on | Virtual, `Sitemap: /wp-sitemap.xml` |
| Yoast | `/sitemap_index.xml` (`/sitemap.xml` also serves the index) | disabled | Adds a `YOAST BLOCK` via `robots_txt` filter at priority 99999. Custom rules: Tools > File editor (writes a physical file) |
| Rank Math | `/sitemap_index.xml`. `/sitemap.xml` = 404 | disabled | Editor stored in `rank-math-options-general[robots_txt_content]` (virtual) |
| AIOSEO | `/sitemap.xml` (also `/sitemap_index.xml`) | disabled | Rules in `aioseo_options` (`tools.robots.rules`), virtual |
| SiteSEO | `/sitemaps.xml` index, `post-sitemap1.xml` etc. | disabled | Virtual, **no Sitemap line** |
| SureRank | `/sitemap_index.xml` | disabled | `robots_txt_content` setting, `surerank/v1/robots-txt` |
| SEOPress | `/sitemaps.xml` | disabled | Points to `/sitemaps.xml`. Editor is **Pro** |
| TSF | `/sitemap.xml` flat urlset, cached | disabled | No editor; filter only |
| Slim SEO | `/sitemap.xml` index (`sitemap-post-type-*.xml`) | disabled | Adds search disallows. Editor in `slim_seo` option (`robots_txt_editable`, `robots_txt_content`) |

Sitemap caches (Confirmed): Rank Math caches files in `wp-content/uploads/rank-math/rank_math_*.xml`; TSF caches in transients (`cache_sitemap`). Both must be cleared before re-reading after a change.

Post types registered after the suite saved its settings can be missing from the sitemap (Confirmed: SEOPress and SiteSEO excluded `product`). `wp-sitemap-robots` must compare public post types with sitemap membership.

**Unresolved:** AIOSEO 5.0.3 on a fresh install listed only `addl`, `category`, and `product_cat` sitemaps; post and product sitemaps were missing. Adapters must not claim AIOSEO's default sitemap contents.

### URL-only signatures — Confirmed

What a public fetch can see for each suite (single post and product page, 2026-10-15). Used by `scripts/detect_url.py`.

| Suite | HTML comment / generator | JSON-LD script tag | REST / other |
|---|---|---|---|
| Yoast | `<!-- This site is optimized with the Yoast SEO plugin v28.7 ... -->` | `class="yoast-schema-graph"` | `yoast_head_json` field, `yoast/v1` namespace |
| Rank Math | `<!-- Search Engine Optimization by Rank Math - https://rankmath.com/ -->` | `class="rank-math-schema"` | `rankmath/v1` namespace |
| AIOSEO | `<!-- All in One SEO 5.0.3 - aioseo.com -->`, `<meta name="generator" content="All in One SEO (AIOSEO) 5.0.3">` | `class="aioseo-schema"` | `aioseo_head_json` field, `aioseo/v1` namespace |
| SiteSEO | none | plain tag (Organization + ImageObject) | `/sitemaps.xml` with stylesheet `/sitemaps.xsl`; no REST namespace |
| SureRank | `<!-- SureRank Meta Data -->`, body class `surerank-<version>` | `id="surerank-schema"` | `surerank/v1` namespace |
| SEOPress | none | `id="website-schema"` on the home page only | `seopress/v1` namespace; `/sitemaps.xml` with stylesheet `/sitemaps_xsl.xsl` |
| The SEO Framework | `<!-- The SEO Framework by Sybre Waaijer -->` | plain tag | none |
| Slim SEO | none | `id="slim-seo-schema"` | `slim-seo` namespace; sitemap stylesheet under `/wp-content/plugins/slim-seo/` |
| WooCommerce core | `<meta name="generator" content="WooCommerce 11.2.1">` | plain tag in the footer, `@context` `https://schema.org/` with `@graph` holding Product | `wc/store/v1` namespace |

A plain (unmarked) JSON-LD block that contains `Product` is attributed to WooCommerce core unless the active suite's adapter says it emits Product in a plain tag. No free first-class suite does.

### Redirects

| Suite | Module | Status |
|---|---|---|
| Yoast | Premium only | Docs-only (Premium) |
| Rank Math | Free Redirections module | Confirmed (`rankmath/v1/updateRedirection` route present) |
| AIOSEO | Pro add-on | Docs-only |
| SiteSEO | Per-post `_siteseo_redirections_*` meta (free) | Confirmed (keys registered) |
| SureRank | None | Confirmed (no module, no route) |
| SEOPress | Per-post `_seopress_redirections_*` (free); redirect manager and 404 log are Pro | Confirmed for per-post keys; Pro is docs-only |
| TSF | Per-post `redirect` meta (no underscore) | Confirmed |
| Slim SEO | Free redirection module (`slim-seo-redirection` namespace) | Confirmed |

### Options (settings stores) — Confirmed

Yoast `wpseo`, `wpseo_titles`, `wpseo_social`, `wpseo_llmstxt`. Rank Math `rank-math-options-general`, `-titles`, `-sitemap`, `rank_math_modules`. AIOSEO `aioseo_options`. SiteSEO `siteseo_{titles,social,advanced,xml_sitemap}_option_name`, `siteseo_toggle`. SEOPress `seopress_{titles,xml_sitemap,social,advanced}_option_name`, `seopress_toggle`. TSF `autodescription-site-settings`. Slim SEO `slim_seo`. SureRank uses its own settings (`surerank/v1/admin/global-settings`).

### Title templates and defaults — Confirmed

Evidence: `results/templates-<slug>.json` (`evals/verify/probe-templates.php`).

| Suite | Template store | Post / product keys | Term / product_cat keys | Notable defaults |
|---|---|---|---|---|
| Yoast | `wpseo_titles` | `title-<pt>`, `metadesc-<pt>`, `noindex-<pt>`, `title-ptarchive-<pt>` | `title-tax-<tax>`, `metadesc-tax-<tax>`, `noindex-tax-<tax>` | `%%title%% %%page%% %%sep%% %%sitename%%`, separator `sc-dash`, `post_format` noindexed |
| Rank Math | `rank-math-options-titles` | `pt_<pt>_title`, `pt_<pt>_description` (`%excerpt%`), `pt_<pt>_robots`, `pt_product_default_rich_snippet` = `product` | `tax_<tax>_title` (`%term% %sep% %sitename%`), `tax_<tax>_description` (`%term_description%`) | `noindex_empty_taxonomies` = `on`. No `tax_product_cat_*` keys stored until settings are saved. `rank_math_modules` has `sitemap`, `rich-snippet`, `woocommerce`; **`redirections` is off by default** |
| AIOSEO | `aioseo_options_dynamic` (JSON) | `searchAppearance.postTypes.<pt>.title` (`#post_title #separator_sa #site_title`), `.metaDescription` | `searchAppearance.taxonomies.<tax>.*` | Separator `&#45;` in `aioseo_options`. Product entries null until settings are saved |
| SiteSEO | `siteseo_titles_option_name` | `titles_single_titles[<pt>][title]` (`%%post_title%% %%sep%% %%sitetitle%%`) and `[description]` (`%%post_excerpt%%`) | `titles_tax_titles[<tax>]` (`%%_category_title%%`) | `titles_sep` |
| SEOPress | `seopress_titles_option_name` | `seopress_titles_single_titles[<pt>]` | `seopress_titles_tax_titles[<tax>]` | **`post_tag` noindexed by default**. Pagination variable `%%current_pagination%%` |
| SureRank | `surerank_settings` (absent until saved) | built-in `%title% - %site_name%` | built-in `%term_title% - %site_name%` | Clearing a per-post field through the API stores the template text instead |
| TSF | `autodescription-site-settings` | none (automatic) | none | `title_separator` hyphen, `title_location` right; date, search, attachment, post-format archives noindexed |
| Slim SEO | `slim_seo` (empty = defaults) | `{{ post.title }} {{ sep }} {{ page }} {{ sep }} {{ site.title }}` | `{{ term.name }} …` | Filters `slim_seo_meta_title`, `slim_seo_meta_description` |

### Unified read/write round trip — Confirmed

`scripts/seo_meta.php` was run against all eight suites on post 5 and `product_cat` term 17: dry run, apply, read-back, rendered `<title>` and robots check, reset. All stored values verified and rendered. Yoast, AIOSEO, and SEOPress og:title and focus keyword verified and rendered; Rank Math nofollow rendered. AIOSEO term writes refused (Pro). Evidence: `results/seo-meta-roundtrip.txt` (`evals/verify/seo-meta-test.sh`).

**Rank Math "not configured" state** — Confirmed: until the setup wizard is completed or skipped, Rank Math prints **no** frontend output (`is_invalid_registration()`). Option `rank_math_registration_skip=1` or constant `RANK_MATH_REGISTRATION_SKIP` releases it. `wp-detect` must report "Rank Math active but not configured" instead of "no SEO output".

**Leftover tables** — Confirmed: plugin tables stay after deactivation (Yoast `wp_yoast_*`, Rank Math `wp_rank_math_*`, AIOSEO `wp_aioseo_*`, SEOPress `wp_seopress_content_analysis`). `wp-detect` must use active plugins, never table presence.

---

## 2. SEO storage quirks — Confirmed

| Suite | Quirk | Safe write path |
|---|---|---|
| Yoast (environment) | Indexables are only saved when `wp_get_environment_type()` is `production` (`Indexable_Helper::should_index_indexables()`, filter `Yoast\WP\SEO\should_index_indexables`). On `local`/`staging`/`development`, meta writes are stored but a page with an existing indexable row keeps rendering old values, and `wp yoast index` refuses to run. Observed 2026-10-15 with `WP_ENVIRONMENT_TYPE=local`: title and noindex stored, render unchanged; with the filter returning true, both rendered. | Verify rendered output after every Yoast write on non-production sites. `seo_meta.php` warns. The probe site keeps an mu-plugin that returns true so Yoast tests reflect production |
| Yoast (posts) | With Yoast **active** on production, direct `_yoast_wpseo_*` post meta updates and deletes sync to `wp_yoast_indexable` at the end of the request (post-meta watcher) and show on the frontend. Meta changed while Yoast was **inactive** (another suite's migration, a deactivated test) leaves the indexable stale: a canonical deleted while Yoast was off was still served after reactivation. | `update_post_meta` with Yoast active, then re-read the frontend. After any change made with Yoast inactive, run `wp yoast index --reindex` (rebuilds all indexables) |
| Yoast (terms) | Term SEO lives in option `wpseo_taxonomy_meta[taxonomy][term_id]` (`wpseo_title`, `wpseo_desc`, ...). The frontend reads `wp_yoast_indexable`; a direct option write **did not** show until the indexable was rebuilt. `WPSEO_Taxonomy_Meta::set_values()` alone also did not refresh it. | Write the option, then `wp_update_term( $id, $taxonomy )` to fire the indexable rebuild. Evidence: `results/term-writes.jsonl` plus the follow-up run recorded below |
| AIOSEO | `_aioseo_*` postmeta is ignored. The row in `wp_aioseo_posts` does not exist until AIOSEO saves the post. Rows persist after AIOSEO is deactivated and come back into effect on reactivation. | `\AIOSEO\Plugin\Common\Models\Post::getPost( $id )`, set fields, `->save()`. A direct table UPDATE works once the row exists |
| SureRank | Individual keys inside the grouped meta are ignored when written raw. | `\SureRank\Inc\API\Post::update_post_meta_common( $id, $data )` and `\SureRank\Inc\API\Term::update_term_meta_common( $id, $data )` |
| Rank Math | No custom table on the meta read path. Sitemap file cache. | `update_post_meta`; clear `uploads/rank-math/rank_math_*.xml` before re-reading sitemaps |
| TSF | Sitemap transient cache. | `update_post_meta`; delete transients before re-reading the sitemap |

Yoast term follow-up run (2026-10-15): option written, frontend title unchanged (`Probe Widgets Archives - Probe`); after `wp_update_term(17,'product_cat')` the title and description were `TTEST title` / `TTEST description`, and `wp_yoast_indexable` row (object_type `term`) held the new values.

---

## 3. Schema extension points

| Suite | Filter(s) | JSON-LD script class | Status |
|---|---|---|---|
| Yoast | `wpseo_schema_graph_pieces`, `wpseo_schema_graph` | `yoast-schema-graph` | Confirmed (filters present in source, class on frontend) |
| Rank Math | `rank_math/json_ld` | `rank-math-schema` | Confirmed |
| AIOSEO | `aioseo_schema_output` | `aioseo-schema` | Confirmed |
| SiteSEO | `siteseo_social_graph_json_ld` (free output is Organization + ImageObject only) | none | Confirmed |
| SureRank | `surerank_set_schema`, `surerank_schema_type_data` | none | Confirmed |
| SEOPress | `seopress_schemas_*` family (free output is WebSite on the home page only) | none | Confirmed |
| TSF | `the_seo_framework_schema_graph_data`, `the_seo_framework_schema_entity_builders`, `the_seo_framework_schema_queued_graph_data` | none | Confirmed |
| Slim SEO | `slim_seo_schema_graph` | none | Confirmed |

---

## 4. Elementor storage — Confirmed

Evidence: `results/elementor-storage.json`, `elementor-test.php`.

- Layout JSON in `_elementor_data`. Must be passed through `wp_slash()` before `update_post_meta`; an unslashed write corrupted it (`json_decode` returned null).
- `_elementor_edit_mode = builder` is required for builder rendering. Related: `_elementor_page_settings`, `_elementor_version`, `_elementor_template_type`, `_elementor_page_assets`, `_elementor_css`, `_elementor_element_cache`.
- On save, Elementor writes a plain HTML fallback into `post_content`. Never edit that fallback; it is regenerated.
- A direct meta write did not render until `wp elementor flush_css` (which also clears the element cache). Preferred path: `\Elementor\Plugin::$instance->documents->get( $id )->save( [ 'elements' => ... ] )`, run as a real user (`--user=<admin>`). Without a user, `save()` silently did nothing.
- Heading tag: `settings.header_size` (not visual size). Text editor: `settings.editor`. Accordion/FAQ: `settings.tabs[].tab_title` / `tab_content`. Image alt: `settings.image.alt`.
- WP-CLI: `wp elementor flush_css`, `wp elementor replace_urls`.
- Elementor Pro Theme Builder (headers, footers, product templates) — Docs-only.
- `scripts/builder_content.php` round trip (2026-10-15, page 22): text edits in a heading and an accordion answer plus an H3-to-H2 level change, saved through `Document::save()` as admin, rendered on the next request with no CSS flush; rollback from the captured `_elementor_data` restored the original render. Evidence: `results/builder-edit.txt`.
- Atomic (v4) widgets `e-heading` (`tag`, `title`), `e-paragraph` (`paragraph`), `e-image` store props as `{"$$type", "value"}` — Confirmed in source, not exercised; dry-run only.

Core editor (Confirmed, same evidence): `wp_update_post` edits to visible text, `core/heading` level (tag and comment attribute together), and inline image alt rendered and rolled back. Block images keep their inline alt: changing the attachment alt did not change an already placed `core/image`.

## 5. Bricks storage — Docs-only

Sources: [Bricks Data Model](https://academy.bricksbuilder.io/developer/schema/), [Content Area Schema](https://academy.bricksbuilder.io/developer/schema/general/content-area/), [Element Schema](https://academy.bricksbuilder.io/developer/schema/elements/common/element/), [Heading Schema](https://academy.bricksbuilder.io/developer/schema/elements/heading/), [Page Settings](https://academy.bricksbuilder.io/builder/interface/page-settings/), [`bricks/frontend/disable_seo`](https://academy.bricksbuilder.io/developer/hooks/filters/bricks-frontend-disable_seo/).

- Content areas in post meta as serialized PHP arrays: `_bricks_page_content_2`, `_bricks_page_header_2`, `_bricks_page_footer_2`. `_bricks_editor_mode = bricks` is required. Page settings in `_bricks_page_settings`.
- Each area is a **flat** array of elements `{id, name, parent, children, settings}` with `parent: 0` at root. Component instances carry `cid`.
- Heading: `name: heading`, `settings.tag` (`h1`...), `settings.text`. Basic text: `name: text-basic`, `settings.text`, `settings.tag`.
- Writes must go through `wp_slash()` (same unslash behavior as Elementor).
- **Correction to the plan:** Bricks has a native SEO layer. Page Settings > SEO prints a document title, meta description, meta keywords, and meta robots, and Bricks prints Open Graph tags. With an SEO suite active, both must be turned off (Bricks > Settings "Disable Bricks SEO meta tags" and "Disable Bricks Open Graph meta tags", or filter `bricks/frontend/disable_seo`). `wp-detect` treats enabled Bricks SEO output as a conflict.

## 6. Divi format — Docs-only

Sources: [Divi 5 block format](https://16wells.github.io/divi-docs/internals/block-format/), [Divi 5 REST notes](https://16wells.github.io/divi-docs/api/rest-api/), [Elegant Themes: Divi 5 and shortcodes](https://www.elegantthemes.com/blog/general-news/divi-5-and-the-move-away-from-shortcodes), [Divi theme options](https://www.elegantthemes.com/documentation/divi/theme-options/).

- Divi 4: `[et_pb_*]` shortcodes in `post_content`. Divi 5: `<!-- wp:divi/* {json} -->` block comments in `post_content`, leaf modules self-closing. Pages can be mixed (Divi 5 backward-compatibility mode).
- Detect per post: `divi/*` blocks only = Divi 5; `et_pb_*` only = Divi 4; both = mixed (read-only); `_et_pb_use_builder = on` with empty content = Divi 4.
- Content created programmatically in Divi 5 format renders but can be invisible to the Visual Builder. v1 treats Divi 5 as **read-only** until confirmed on a test site (plan risk table).
- Divi Theme Options > SEO has custom titles, meta descriptions, keywords, and canonicals (homepage, single, index). With an SEO suite active these must be off; `wp-detect` reports enabled Divi SEO options as a conflict.

---

## 7. Theme schema and breadcrumbs

Evidence: `results/theme-<theme>-none.json` and `results/theme-<theme>-wordpress-seo.json` (single post and category archive, without and with Yoast).

| Theme | Default schema | Breadcrumbs | Off switch for theme schema / breadcrumb source | Status |
|---|---|---|---|---|
| Twenty Twenty-Five | None | None | n/a | Confirmed |
| Hello Elementor | None | None | n/a. Prints the page title H1 in addition to an Elementor heading widget H1 (duplicate H1) unless the page hides the title | Confirmed |
| Astra | Microdata: Blog, CreativeWork, Organization, Person, SiteNavigationElement, WPHeader, WPFooter | Off by default (`breadcrumb-position`) | Filters `astra_schema_enabled` (`inc/schema/class-astra-schema.php`), `astra_breadcrumb_schema_enabled` | Confirmed |
| GeneratePress | Microdata | None | Filter `generate_schema_type` (default `microdata`; `inc/theme-functions.php`) | Confirmed |
| Kadence | Microdata (Blog, WPHeader) | Option `breadcrumb_engine` (`rankmath`, `yoast`, `seopress`, or theme) | Theme option `microdata`, filter `kadence_microdata` | Confirmed |
| OceanWP | Microdata incl. Article, BreadcrumbList, Brand, WPSideBar | Visible by default (`oceanwp_breadcrumb_trail`, `oceanwp_breadcrumb_trail_args`) | Theme mod `ocean_schema_markup` (default true), filter `ocean_schema_markup` (`inc/helpers.php`) | Confirmed |
| Blocksy | Microdata | Theme mod `breadcrumbs_source` | Theme mod `enable_schema_org_markup` (default `yes`; `inc/schema-org.php`) | Confirmed |
| Neve | None | Renders `yoast_breadcrumb` / `rank_math_the_breadcrumbs` when available (`inc/views/breadcrumbs.php`) | n/a | Confirmed |
| Flatsome | Unknown | Theme breadcrumbs, UX Builder shop layouts | Unknown | Docs-only: content stored as UX Builder shortcodes in `post_content` ([Respira Flatsome notes](https://www.respira.press/docs/builders/flatsome)); reusable UX Blocks embed via `[block id="..."]`. Read-only in v1 |
| Divi | See section 6 | Divi theme options | Divi Theme Options > SEO | Docs-only |
| Bricks | See section 5 | Bricks breadcrumbs element | Bricks settings / `bricks/frontend/disable_seo` | Docs-only |

Other theme findings (Confirmed):

- **Hello Elementor prints a second meta description.** `hello_elementor_add_description_meta_tag` (wp_head) prints `<meta name="description">` from the excerpt on every singular page with one, regardless of SEO plugins. On product 13 (short description set) the page carried two description tags with Yoast, Rank Math, and Slim SEO. Option `hello_elementor_settings_description_meta_tag = true` (Hello > Settings) or filter `hello_elementor_description_meta_tag` removes it; with the option set only the suite's tag remained. `wp-detect` raises `theme-seo-output` (WP-CLI from settings, URL mode from a product with a short description). No other first-class theme prints meta descriptions, Open Graph, or JSON-LD (source scan).
- Theme hooks, performance option names, and version constants in `references/themes/*.md` are Confirmed in theme source (2026-10-15).

- OceanWP single posts print **"Blog"** as the H1 from the page header (theme mod `ocean_blog_single_page_header_title`, default `blog`); the post title is not an H1. Audits must not report "missing H1" as a content bug there; the fix is that theme mod.
- Category archive H1 text: TT5 `Category: X`, Blocksy `Category X`, others `X`.

---

## 8. Sitemap ownership — Confirmed

See section 1 table. Every first-class suite disables core `wp-sitemap.xml`. With no suite, core serves it.

## 9. Robots handling — Confirmed

All suites leave robots.txt virtual by default. Only Yoast's file editor writes a physical `robots.txt`; a physical file overrides every virtual rule. `wp-ai-crawlers` must check for a physical file before suggesting a suite editor.

Editor writes through `suite_settings.php robots` (evidence `results/geo-combos.txt`): Rank Math (`robots_txt_content` replaces the whole virtual file) and AIOSEO (`tools.robots.rules` JSON rules merged per user agent with the core output) applied, served, and rolled back to a byte-identical file. Yoast refused with the hand-over reason. Slim SEO (`slim_seo[robots_txt_editable, robots_txt_content]`) and SureRank (`surerank_robots_txt_content`, sanitized with `sanitize_textarea_field`) are Confirmed in code only.

## 9a. llms.txt generators — Confirmed

| Suite | Switch | Serving | Evidence |
|---|---|---|---|
| Rank Math | Module `llms-txt` (`Helper::update_modules`, then rewrite rules cleared) | Virtual, rewrite `^llms\.txt$`, `text/plain`, `X-Robots-Tag: noindex, nofollow`, "Generated by Rank Math SEO" line before the H1. Lists only posts passing `Helper::is_post_indexable`, but WooCommerce's cart and account pages (noindexed by WooCommerce, not Rank Math) were listed; `seo_meta.php set post <cart> noindex=true` removed the cart entry, `noindex=default` restored it | On, served, off, 404 again |
| Yoast 28.7 | `wpseo[enable_llms_txt]`; watcher on `update_option_wpseo` | Physical file at the home path written immediately (UTF-8 BOM, `# Site`, "Generated by Yoast SEO" line, Pages, Posts, Products, Categories, Product categories, Optional), cron `wpseo_llms_txt_population` weekly; deleted when the option turns off | On, file written and parsed, off, file removed |
| AIOSEO 5.0.3 | `aioseo_options` `sitemap.llms.enable` | Physical file next to `wp-content` via Action Scheduler (code); dry run only in evals | Dry run |
| SiteSEO, SEOPress, TSF, Slim SEO, SureRank | None in free | — | Code search |

---

## 10. WooCommerce schema owner — Confirmed (free versions)

Evidence: `results/shop-<slug>.json` (`probe-shop.py`).

| Stack | Product JSON-LD on single product |
|---|---|
| WooCommerce only | One unclassed block: Product + Offer + BreadcrumbList |
| + Yoast (free) | Yoast WebPage + BreadcrumbList graph **and** the WooCommerce Product block. Disconnected; two BreadcrumbLists |
| + Rank Math (free, WooCommerce module on) | Rank Math replaces the WooCommerce Product with its own |
| + AIOSEO (free) | AIOSEO graph and a separate WooCommerce Product block |
| + SureRank (free) | WooCommerce Product schema removed; **no** Product schema emitted |
| + Slim SEO | WooCommerce Product block plus a Slim SEO graph with its own BreadcrumbList (two BreadcrumbLists) |
| + SEOPress (free) | Only the WooCommerce Product block; SEOPress adds no JSON-LD on products |
| + SiteSEO (free) | SiteSEO Organization + ImageObject plus the WooCommerce Product block |
| + TSF | TSF WebSite/WebPage/BreadcrumbList graph plus the WooCommerce Product block (two BreadcrumbLists) |

Under every free suite except Rank Math and SureRank, WooCommerce core stays the Product owner.

Docs-only: Yoast WooCommerce SEO add-on merges Product into the Yoast graph; Rank Math Pro, AIOSEO Pro, SEOPress Pro, SiteSEO Pro, and SureRank Pro add Product schema features. Skills skip these fields unless the add-on is detected.

Variation URLs (`?attribute_size=S`) canonicalize to the parent product under every suite (Confirmed).

## 11. Product and category SEO fields — Confirmed

Products are a post type, so product SEO fields use the same post meta keys as section 1.

`product_cat` term SEO (evidence `results/term-writes.jsonl`, term 17):

| Suite | Term storage | Direct write honored |
|---|---|---|
| Yoast | Option `wpseo_taxonomy_meta[product_cat][id]` (`wpseo_title`, `wpseo_desc`, ...) | Only after `wp_update_term()` (indexable rebuild) |
| Rank Math | Term meta `rank_math_title`, `rank_math_description`, ... | Yes |
| AIOSEO | `wp_aioseo_terms` table is Pro; absent in free | **Unsupported** in free |
| SiteSEO | Term meta `_siteseo_titles_title`, `_siteseo_titles_desc`, ... | Yes |
| SureRank | Grouped term meta via `Term::update_term_meta_common()` | Yes (via API) |
| SEOPress | Term meta `_seopress_titles_title`, `_seopress_titles_desc`, ... | Yes |
| TSF | Term meta array `autodescription-term-settings` (`doctitle`, `description`, `canonical`, `noindex`) | Yes (` - Site` appended) |
| Slim SEO | Term meta array `slim_seo` (`title`, `description`, ...) | Yes |

REST: WooCommerce `wc/v3` requires auth (anonymous = 401). The Store API `wc/store/v1/products` is public and returns name, description, short description, SKU, prices, images, categories (useful for URL-only audits).

## 12. Catalog indexation — Confirmed

Evidence: `results/shop-*.json`.

- WooCommerce core noindexes cart, checkout, my-account, and product search.
- **WooCommerce "Coming soon" mode** (`woocommerce_coming_soon = yes`, with `woocommerce_store_pages_only = yes` limiting it to store pages) serves logged-out visitors and crawlers a placeholder: the product page kept its `<title>` but printed no Product JSON-LD. The option was found switched on in the probe site mid-session without being set by the probes; cause not identified (**Unresolved**). `wp-detect` reports it as a critical conflict on any non-local environment, and shop probes must check it before trusting a missing Product block.
- **SEOPress free sets cart, checkout, and my-account to `index, follow`**, overriding WooCommerce. **SiteSEO** set product search to `index`.
- Hidden (`exclude-from-catalog`, `exclude-from-search` in `product_visibility`) and out-of-stock (`outofstock`) products are indexable and in the sitemap under every suite except Slim SEO, which excludes hidden products.
- Rank Math: `pt_product_sitemap=on`; `product_cat` sitemap off by default (`tax_product_cat_sitemap` unset).
- SEOPress and SiteSEO: `product` missing from the sitemap post-type list when WooCommerce was activated after the suite.

Re-run with `scripts/woo_catalog.php indexation` (evidence `results/woo-catalog.txt`, `evals/verify/woo-catalog-test.sh`; fixtures `evals/verify/woo-fixtures.php` add out-of-stock product, private product, thin category, gallery image without alt):

- **Noindexed cart, checkout, and my-account pages are still listed in the sitemap** with no suite (core `wp-sitemap.xml`) and under Yoast, Rank Math, AIOSEO, SiteSEO, SureRank, and Slim SEO. TSF leaves them out. SEOPress lists them and indexes them.
- Hidden products are left out of the sitemap by AIOSEO and Slim SEO; every other suite that lists products includes them. Out-of-stock products are listed by every suite that lists products.
- **TSF caches its sitemap** in a transient: the first run showed no products and no store pages until `wp transient delete --all`.
- **AIOSEO's sitemap index** (`/sitemap.xml`, `<loc>` wrapped in CDATA) listed only `addl`, `category`, and `product_cat` child sitemaps; `page-sitemap.xml` and `product-sitemap.xml` served normally when requested directly. Persisted after `aioseo()->core->cache->clear()`. Cause not identified, possibly the SQLite drop-in (**Unresolved**). `woo_catalog.php` reports such children as `unlisted_children`.
- Faceted URLs (evidence `results/woo-facets.txt`): `?orderby=price` on shop and category, and `?filter_size=s` on shop, print a canonical to the clean archive and stay `index` under all eight suites. With no suite there is no canonical on archives.
- `woo_catalog.php set short` and `set catdesc` round trip with read-back and rollback. Term descriptions pass through kses: `<p>` was stripped on save, `<strong>` kept. Gallery alt via `builder_content.php set_alt` on product 13 verified.

## 13. Product content storage — Confirmed (classic), Docs-only (builder templates)

- Long description: `post_content`. Short description: `post_excerpt`. Category description: term `description`.
- Featured image: `_thumbnail_id`. Gallery: `_product_image_gallery` (comma-separated attachment IDs). Alt text: attachment meta `_wp_attachment_image_alt`.
- Read-only context: SKU `_sku`, GTIN `_global_unique_id`, prices `_price` / `_regular_price` / `_sale_price`, `_stock_status`, catalog visibility via the `product_visibility` taxonomy, variations as child `product_variation` posts.
- Builder-owned product templates (Elementor Pro Theme Builder, Bricks templates, Divi Theme Builder, Flatsome UX Builder product layouts) — Docs-only. The template lives in a separate template post, so product text still lives in `post_content` / `post_excerpt` unless the product itself is built with the builder (`_elementor_edit_mode = builder` on the product). The WooCommerce adapter must check that flag before a description write.

---

## Gate status

| Plan matrix row | Status |
|---|---|
| SEO plugin contract | Confirmed for all 8 suites (free). Pro features Docs-only. AIOSEO default sitemap contents Unresolved |
| SEO storage quirks | Confirmed, including Yoast's production-only indexables |
| Schema extension points | Confirmed |
| Elementor storage | Confirmed (Pro Theme Builder Docs-only) |
| Bricks storage | Docs-only. Bricks adapter writes stay dry-run only until confirmed |
| Divi format | Docs-only. Divi 4 and 5 read-only in v1 |
| Theme schema and breadcrumbs | Confirmed for 8 free themes. Flatsome, Divi, Bricks Docs-only |
| Sitemap ownership | Confirmed |
| Robots handling | Confirmed. Editor writes applied and rolled back on Rank Math and AIOSEO; Slim SEO and SureRank Confirmed in code |
| llms.txt generators | Confirmed for Rank Math and Yoast (on/off cycle); AIOSEO in code and dry run |
| WooCommerce schema owner | Confirmed (free). Paid add-ons Docs-only |
| Product and category SEO fields | Confirmed. AIOSEO term SEO Unsupported in free |
| Catalog indexation | Confirmed |
| Product content storage | Confirmed (classic). Builder templates Docs-only |
| Write safety layer | Confirmed on Rank Math + WooCommerce + Elementor + Hello: `safe_write.py` dry run by default, confirmation refused for "yes"/"go ahead", apply with read-back on suite meta, WooCommerce short description, Elementor text, robots editor, and llms.txt; rollback replay restored every value; price, Divi, non-whitelisted script, cap, and two-suite refusals; stop on first error. Evidence: `results/safety.txt` (`evals/verify/safety_test.py`) |
| Eval matrix (Phase 5) | Confirmed: 8 priority combos (Rank Math or Yoast with Elementor, blocks, or stored Bricks/Divi content, on Hello, Astra, or TT5; two shops), 6 other-suite combos, 5 theme combos; 641 rubric items pass and the probe is restored. Sitemap owners for SiteSEO, SureRank, SEOPress, and TSF are recognised by their stylesheets; TSF JSON-LD by its comment pair; SiteSEO JSON-LD stays `plain`. Evidence: `evals/results/summary.txt` (`evals/run.py`, rubric `evals/RUBRIC.md`, baseline `evals/baseline.json`) |
