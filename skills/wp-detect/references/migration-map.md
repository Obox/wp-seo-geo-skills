# SEO suite migration map

Used by `wp-migration-check`. Covers what each suite stores per object and how values map between suites, so a switch (or a half-finished import) can be checked without trusting the importer.

`scripts/migration_check.php` reads every suite's raw storage whether or not the plugin is active, then compares leftovers with the active suite field by field. It never writes. Copying a value is a normal `seo_meta.php set` under the active suite, one object at a time, after review.

Status labels follow [`verification-matrix.md`](verification-matrix.md): **Verified** means read and written on the test site by `seo_meta.php` and `migration_check.php` (evidence: `evals/verify/results/migration.txt` and the suite rows in the matrix). **Docs-only** means taken from the suite's docs or importer and not exercised here.

## Shared fields (all eight suites)

Every suite stores these per post. `migration_check.php` compares only these.

| Field | Yoast | Rank Math | AIOSEO | SEOPress | SiteSEO | TSF | Slim SEO | SureRank |
|---|---|---|---|---|---|---|---|---|
| Title | `_yoast_wpseo_title` | `rank_math_title` | `wp_aioseo_posts.title` | `_seopress_titles_title` | `_siteseo_titles_title` | `_genesis_title` | `slim_seo[title]` | `surerank_settings_general[page_title]` |
| Description | `_yoast_wpseo_metadesc` | `rank_math_description` | `.description` | `_seopress_titles_desc` | `_siteseo_titles_desc` | `_genesis_description` | `slim_seo[description]` | `[page_description]` |
| Canonical | `_yoast_wpseo_canonical` | `rank_math_canonical_url` | `.canonical_url` | `_seopress_robots_canonical` | `_siteseo_robots_canonical` | `_genesis_canonical_uri` | `slim_seo[canonical]` | `[canonical_url]` |
| Noindex | `_yoast_wpseo_meta-robots-noindex` (`1` noindex, `2` index, empty default) | `rank_math_robots` array contains `noindex` / `index` | `.robots_default=0` + `.robots_noindex` | `_seopress_robots_index=yes` | `_siteseo_robots_index=yes` | `_genesis_noindex` (`1` / `-1` / `0`) | `slim_seo[noindex]` | `surerank_settings_post_no_index` (`yes` / `no`) |
| Nofollow | `_yoast_wpseo_meta-robots-nofollow=1` | `rank_math_robots` contains `nofollow` | `.robots_nofollow` | `_seopress_robots_follow=yes` | `_siteseo_robots_follow=yes` | `_genesis_nofollow` | none | `surerank_settings_post_no_follow` |
| Focus keyword | `_yoast_wpseo_focuskw` | `rank_math_focus_keyword` (comma list; first is primary) | `.focus_keyword` or `.keyphrases` JSON `focus.keyphrase` | `_seopress_analysis_target_kw` (comma list) | none read | none | none | none |
| OG title | `_yoast_wpseo_opengraph-title` | `rank_math_facebook_title` | `.og_title` | `_seopress_social_fb_title` | none read | `_open_graph_title` | none | none read |
| OG description | `_yoast_wpseo_opengraph-description` | `rank_math_facebook_description` | `.og_description` | `_seopress_social_fb_desc` | none read | `_open_graph_description` | none | none read |

Status: title, description, canonical, noindex and nofollow are **Verified** for all eight suites on posts (`seo_meta.php` round trips). Focus keyword and OG are **Verified** for Yoast, Rank Math, AIOSEO and SEOPress posts; TSF OG keys are **Docs-only**.

Terms:

| Suite | Term storage | Status |
|---|---|---|
| Yoast | option `wpseo_taxonomy_meta[<taxonomy>][<term_id>]` keys `wpseo_title`, `wpseo_desc`, `wpseo_canonical`, `wpseo_noindex` (`noindex` / `index` / `default`), `wpseo_focuskw`, `wpseo_opengraph-title`, `wpseo_opengraph-description` | Verified (title, description, canonical, noindex) |
| Rank Math | term meta, same keys as posts | Verified |
| AIOSEO | `wp_aioseo_terms` (Pro only; free has no per-term storage) | Docs-only |
| SEOPress, SiteSEO | term meta, same keys as posts | Verified |
| TSF | term meta `autodescription-term-settings[doctitle, description, canonical, noindex, nofollow]` | Verified |
| Slim SEO | term meta `slim_seo` array | Verified |
| SureRank | term meta, same keys as posts | Verified |

## Yoast ↔ Rank Math (full map)

The most common switch, both directions. Rank Math's importer (Rank Math → Status & Tools → Import & Export → Other Plugins) and Yoast's importer (Yoast → Tools → Import and Export → Import from other SEO plugins) cover most of this. Run `migration_check.php compare` after either importer to catch what it skipped.

### Post meta

| Yoast | Rank Math | Notes | Status |
|---|---|---|---|
| `_yoast_wpseo_title` | `rank_math_title` | Translate variables (table below) | Verified |
| `_yoast_wpseo_metadesc` | `rank_math_description` | Translate variables | Verified |
| `_yoast_wpseo_canonical` | `rank_math_canonical_url` | | Verified |
| `_yoast_wpseo_meta-robots-noindex` = `1` | `rank_math_robots` includes `noindex` | `2` maps to `index`; empty maps to no entry (template default) | Verified |
| `_yoast_wpseo_meta-robots-nofollow` = `1` | `rank_math_robots` includes `nofollow` | | Verified |
| `_yoast_wpseo_meta-robots-adv` (`noimageindex,noarchive,nosnippet`) | `rank_math_robots` entries of the same names | | Docs-only |
| `_yoast_wpseo_focuskw` | `rank_math_focus_keyword` (first item) | Yoast Premium related keyphrases (`_yoast_wpseo_focuskeywords` JSON) become further comma items | Verified (primary), Docs-only (related) |
| `_yoast_wpseo_opengraph-title` / `-description` | `rank_math_facebook_title` / `_description` | | Verified |
| `_yoast_wpseo_opengraph-image`, `-image-id` | `rank_math_facebook_image`, `rank_math_facebook_image_id` | | Docs-only |
| `_yoast_wpseo_twitter-title` / `-description` / `-image` | `rank_math_twitter_title` / `_description` / `_image` | Rank Math uses them only when `rank_math_twitter_use_facebook` is `off` | Docs-only |
| `_yoast_wpseo_primary_category` (and `_yoast_wpseo_primary_<taxonomy>`) | `rank_math_primary_category` (`rank_math_primary_<taxonomy>`) | WooCommerce `product_cat` primary term affects breadcrumbs and permalinks | Docs-only |
| `_yoast_wpseo_bctitle` | `rank_math_breadcrumb_title` | | Docs-only |
| `_yoast_wpseo_schema_page_type`, `_yoast_wpseo_schema_article_type` | Rank Math schema (`rank_math_schema_<Type>` meta) | Not a key-to-key copy; Rank Math builds schema per type. Re-pick in the Rank Math editor | Docs-only |
| `_yoast_wpseo_content_score`, `_yoast_wpseo_linkdex`, `_yoast_wpseo_estimated-reading-time-minutes` | `rank_math_seo_score` | Scores are recomputed, never copied | n/a |

### Term meta

| Yoast `wpseo_taxonomy_meta[tax][id][...]` | Rank Math term meta | Status |
|---|---|---|
| `wpseo_title` | `rank_math_title` | Verified |
| `wpseo_desc` | `rank_math_description` | Verified |
| `wpseo_canonical` | `rank_math_canonical_url` | Verified |
| `wpseo_noindex` (`noindex` / `index` / `default`) | `rank_math_robots` (`noindex` / `index` / no entry) | Verified |
| `wpseo_focuskw` | `rank_math_focus_keyword` | Verified |
| `wpseo_opengraph-title`, `wpseo_opengraph-description` | `rank_math_facebook_title`, `rank_math_facebook_description` | Docs-only |

### Site settings (manual, never scripted)

Templates, separators, archive noindex switches, sitemap inclusion and knowledge-graph settings live in options (`wpseo_titles`, `wpseo_social`, `wpseo` ↔ `rank-math-options-titles`, `rank-math-options-general`, `rank-math-options-sitemap`). Compare them by rendered output instead: run `drift.py baseline` before the switch and `drift.py check` after. Any title, description, robots, canonical or sitemap change on a page with no stored value is a template difference.

### Redirects

| From | To | Notes |
|---|---|---|
| Yoast Premium option `wpseo-premium-redirects-base` | Rank Math table `wp_rank_math_redirections` | Rank Math's importer copies them. Count both sides with `migration_check.php summary` (`redirect_stores`) |
| Redirection plugin `wp_redirection_items` | either suite or keep the plugin | Keep one redirect owner; two owners can loop |

Redirect rules are never written by this pack. Status: Docs-only.

## Title variables

A value copied without translation prints literally (for example a title that reads `%%title%% %%sep%% Site`). `migration_check.php` flags any stored title, description or OG value under the active suite that uses another suite's syntax (`untranslated-variable`) and any leftover value that would need translation (`variables` on `not-migrated` rows).

| Meaning | Yoast | Rank Math | SEOPress / SiteSEO | AIOSEO | Slim SEO |
|---|---|---|---|---|---|
| Post title | `%%title%%` | `%title%` | `%%post_title%%` | `#post_title` | `{{ post.title }}` |
| Site name | `%%sitename%%` | `%sitename%` | `%%sitetitle%%` | `#site_title` | `{{ site.title }}` |
| Tagline | `%%sitedesc%%` | `%sitedesc%` | `%%tagline%%` | `#tagline` | `{{ site.description }}` |
| Separator | `%%sep%%` | `%sep%` | `%%sep%%` | `#separator_sa` | `{{ sep }}` |
| Excerpt | `%%excerpt%%` | `%excerpt%` | `%%post_excerpt%%` | `#post_excerpt` | `{{ post.excerpt }}` |
| Term name | `%%term_title%%` | `%term%` | `%%term_title%%` | `#taxonomy_title` | `{{ term.name }}` |
| Primary category | `%%primary_category%%` | `%primary_taxonomy_terms%` | `%%_category_title%%` | `#category_title` | none |
| Page number | `%%page%%` | `%page%` | `%%current_pagination%%` | `#page_number` | `{{ page }}` |
| Current year | `%%currentyear%%` | `%currentyear%` | `%%currentyear%%` | `#current_year` | `{{ current.year }}` |

Status: detection of a Yoast-syntax value stored under Rank Math is **Verified** (`evals/verify/results/migration.txt`); the other syntax families (`%x%`, `#x`, `{{ x }}`) use the same matcher but were not planted. Variable names confirmed in stored defaults or source (`plugins/yoast.md` and `plugins/rankmath.md`, Templates): Yoast `%%title%%`, `%%page%%`, `%%sep%%`, `%%sitename%%`, `%%term_title%%`; Rank Math `%title%`, `%sep%`, `%sitename%`, `%page%`, `%excerpt%`, `%term%`, `%term_description%`. Every other name in the table is **Docs-only**: check it against the target suite's variable list before translating. TSF stores literal text and has no variables. SureRank variable names are not listed because they were not confirmed.

## Reading `compare` results

| Code | Meaning | Usual action |
|---|---|---|
| `noindex-not-carried` (high) | Page was noindex under the old suite and is indexable now (or the reverse) | Confirm intent with the owner; a lost noindex can expose thin or private pages |
| `untranslated-variable` (high) | Active suite holds a value in another suite's syntax | Translate and set with `seo_meta.php set` |
| `not-migrated` (medium for title, description, canonical; low otherwise) | Old suite has a value, active suite is empty, so a template prints | Copy after review; skip if the template output is better |
| `value-differs` (review) | Both suites hold different values | Usually edited after the switch; no action unless the old one was better |
| `nofollow-not-carried` (medium) | Same as noindex for nofollow | Confirm intent |

Leftover meta is harmless to rendering (inactive suites print nothing), so never delete it. It is the rollback path if the switch is reverted.

## Never

- Delete old suite meta, options or tables.
- Run `wp search-replace` on meta keys to "rename" one suite's storage to another's.
- Copy values while two suites are active (`compare` refuses).
- Copy site settings or schema by key; re-create them in the new suite's settings and verify by rendered output.
