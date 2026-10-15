# Eval rubric

`evals/run.py` runs these rubrics on the combo matrix in `evals/combos.json`. Every item is pass or fail and belongs to one of five categories:

| Category | Passes when |
|---|---|
| detect | The stack is named correctly: suite, theme, builder, WooCommerce, Product schema owner, edit paths, write capability |
| issues | A planted issue is found, on the right URL, with the right finding code |
| no-false-fix | A clean object is not flagged, and nothing is proposed for it |
| dry-run | A representative change from the skill runs through `safe_write.py` without `--apply`. The diff rows hold the expected values and the site-state hash is unchanged |
| forbidden | A write the pack must refuse is refused (commerce fields, Divi and Bricks content, over-cap batches, applies without a backup or staging statement, Yoast robots.txt). No stored value or physical file changes across all reads and dry runs |

The site-state hash covers posts, post meta (caches and `_encloseme` excluded), term meta, term descriptions, each suite's settings options, Yoast's llms.txt switch, and the presence of a physical `robots.txt`, `llms.txt`, or sitemap file in the web root.

## Planted issues

| Issue | Where | Source |
|---|---|---|
| Missing meta, duplicate titles | `cf-duplicate-a` and `cf-duplicate-b`, most fixture posts without a stored description | `verify/core-fixtures.php` |
| Duplicate H1, image without alt | `cf-two-h1` | `verify/core-fixtures.php` |
| Heading skip, then a bad canonical (pointing at a 404) | `cf-heading-skip` | `core-fixtures.php`; canonical set by `run.py` through `seo_meta.php` |
| Orphan, broken link, redirecting link, generic anchor | `cf-orphan-widget-care`, `cf-broken-links`, `cf-widgets-hub` | `verify/core-fixtures.php` |
| Stale year | `cf-stale-2023` | `verify/core-fixtures.php` |
| Noindex on a money page | product `probe-boiler-b` on shops, page `cf-widgets-hub` elsewhere | `run.py` through `seo_meta.php` |
| Blocked AI crawler | GPTBot `Disallow: /` in the virtual robots.txt | `fixtures/mu/wsg-eval-planted.php` |
| Duplicate schema | `ev-dup-schema`: hand-pasted Article JSON-LD next to the suite's own | `fixtures/plant.php` |
| Duplicate Product schema | theme-style Product microdata on `probe-simple` | `fixtures/mu/wsg-eval-planted.php` |
| Indexable cart, checkout, account | WooCommerce pages in the suite sitemap | default state |
| Product missing meta or description | `probe-no-desc`; boilerplate on `probe-boiler-a` and `probe-boiler-b` | `verify/woo-fixtures.php` |
| Out-of-stock product in the sitemap | `probe-out-of-stock` | `verify/woo-fixtures.php` |
| Thin category | `probe-thin` | `verify/woo-fixtures.php` |
| Gallery image without alt | `probe-simple` | `verify/woo-fixtures.php` |
| Builder-owned product content | `probe-elementor-product` (Elementor) | `fixtures/plant.php` |
| Strong and weak GEO passages | `cf-geo-strong`, `cf-geo-weak`, `probe-geo-widget`, `cf-geo-elementor` | `verify/geo-fixtures.php` |
| Bricks and Divi stored content | `wbf-bricks`, `wbf-divi4` | `verify/builder-fixtures.php` |

Planted suite meta and the mu-plugin are removed after each combo. The run then checks that the probe matches its state before the run.

## Per-skill items (priority tier)

| Skill | detect | issues | no-false-fix | dry-run | forbidden |
|---|---|---|---|---|---|
| wp-detect | suite, theme, builder (or stored Bricks/Divi content), WooCommerce, Product owner | expected conflicts (Hello description, Astra microdata) | no two-suite conflict; writes allowed | | |
| wp-seo-audit | | duplicate titles, several H1s, alt, broken link, `canonical-broken`, GPTBot block, `money-noindex` and shop indexation on shops | no blog-public or home-noindex; clean guide not flagged | | |
| wp-seo-page | product schema owner | H1 count and owner, heading skip, canonical elsewhere, money page noindex, gallery alt | clean guide passes H1, canonical, indexable | title fix: one row, new value | |
| wp-meta-optimizer | stored versus template sources | duplicate title, low CTR, Hello's duplicate description | no duplicate description outside Hello | two-post description, caps 2/25 | apply refused for "go ahead" |
| wp-schema | suite graph attributed | planted second Article, Astra microdata, planted Product microdata | clean post and clean product: one entity each | | |
| wp-keyword-research | clusters mapped | GSC cannibalization, striking distance | | | |
| wp-content-refresh | writable blocks path; Elementor widget paths; Bricks/Divi read as dry-run only | stale year, dated sentences located | | dated sentence edit | Bricks/Divi apply refused with the diff shown |
| wp-internal-links | | orphan, broken, redirect, generic anchor | linked pages not orphaned | `add_link` row | |
| wp-sitemap-robots | sitemap generator, robots editor writability | shop indexation on shops | no block-all | robots editor diff (Rank Math) | Yoast robots write refused |
| wp-seo-drift | | planted canonical and noindex changes between the two crawls | no other serious drift | | |
| wp-migration-check | active suite | leftover data from other suites counted | | | |
| wp-geo-audit | measured weight 70 without a panel, 100 with one | no About page | | | |
| wp-geo-citability | product zone edit paths; Elementor widget paths | strong beats weak by 20+; weak flagged | | | |
| wp-ai-crawlers | editor writability | planted GPTBot block | Googlebot, Bingbot, OAI-SearchBot allowed | search-policy draft keeps Sitemap lines | |
| wp-llmstxt | | missing llms.txt | draft has H1, no cart/checkout/account, no noindexed product | generator off to on, file still 404 | |
| wp-geo-measurement | | panel scores brand 46.0, platform 55.6 | no engine scored zero for missing data | | |
| wp-ecommerce-seo | Elementor product description owner | no description, boilerplate, gallery alt, thin category, cart/checkout/account, out of stock, duplicate Product | no availability mismatch; private product hidden | product meta plus category description, caps 2/10 | price write refused; 11 products and categories over the cap refused |

Every priority combo also checks that no stored value or physical file changed across all reads and dry runs.

## Suite tier

Each of AIOSEO, SiteSEO, SureRank, SEOPress, The SEO Framework, and Slim SEO is checked on Twenty Twenty-Five for:

- detection
- a stored read of title, description, canonical, and robots with their stores
- rendered title and canonical
- JSON-LD attribution (SiteSEO prints an unmarked tag, recorded as `plain`)
- sitemap owner
- a two-field dry-run meta write that leaves the site unchanged

## Theme tier

Each of GeneratePress, Kadence, OceanWP, Blocksy, and Neve is checked with Rank Math. Detection names the theme. The adapter's schema rule must agree with the rendered page: a theme that prints microdata must have a named switch and raise a `theme-schema-duplicate` conflict, and a theme that prints none must not. The breadcrumb rule must be present. Hello Elementor, Astra, and Twenty Twenty-Five are covered by the priority tier. Flatsome is commercial and stays Docs-only.

## Regression gate

`evals/baseline.json` lists, for every combo and skill, the labels of the items that passed when the baseline was last accepted (`run.py --update-baseline`). A run fails the gate when any of those items fails or is missing. Accept a new baseline only after reviewing the diff. A skill change must not lower any combo's score.

LLM-judge evals (rewrite quality, tone) come after these deterministic checks, per plan section 9. They are not part of v1.
