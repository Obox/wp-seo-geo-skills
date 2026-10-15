# Access levels

Every skill works at three access levels and degrades gracefully. `wp-detect` records the best level available in `fingerprint.access.level`. Ask the user which level they have only when nothing in the session tells you.

| Level | How | Reads | Writes |
|---|---|---|---|
| `url` | HTTP fetch of the public site (`scripts/fetch.py`) | Rendered HTML, headers, robots.txt, sitemaps, llms.txt, public REST (`/wp-json/`), WooCommerce Store API | None. Audit only |
| `wp-cli` | Shell on the server or a local copy (`wp` in the site root, or `wp --ssh=...`) | Everything: post meta, term meta, options, custom tables, plugin and theme versions | Through adapter write paths, after the safety preflight. Preferred for bulk work |
| `rest` | WP REST API with an Application Password | Posts, terms, and any meta the suite registers for REST, plus suite REST routes | Only fields the adapter marks REST-writable. Many SEO fields are not exposed; see each adapter |

## Choosing a level

1. If a `wp` command works in the session (`wp core version` succeeds), use `wp-cli`.
2. Else if the user supplied a site URL plus `WP_USER` and `WP_APP_PASSWORD` in the environment, use `rest`.
3. Else use `url`.

Never ask the user to paste a password into chat. Ask them to export it as an environment variable.

## What URL-only can still tell you

- Which SEO suite is active, from generator comments, JSON-LD classes (`yoast-schema-graph`, `rank-math-schema`, `aioseo-schema`), REST fields (`yoast_head_json`, `aioseo_head_json`), and namespaces in `/wp-json/`.
- Theme and builder from asset paths (`/wp-content/themes/<slug>/`, `elementor-`, `brxe-`, `et_pb_`), body classes, and generator meta.
- WooCommerce from `/wp-json/wc/store/v1/` and `woocommerce` body classes.
- Sitemap owner from which sitemap URL answers.

Label every URL-only inference as inferred, not confirmed.

## REST exposure of SEO fields (summary)

Confirmed on the test site; details in each adapter and in `../verification-matrix.md` section 1.

| Suite | Read over REST | Write over REST |
|---|---|---|
| Yoast | `yoast_head_json` on every public post type (rendered head, read-only, public) | `_yoast_wpseo_title`, `_yoast_wpseo_metadesc`, `_yoast_wpseo_focuskw` on `post` only, authenticated. Pages, products, and other types: not writable over REST |
| Rank Math | No `wp/v2` fields; `rankmath/v1/getHead` only with Headless CMS Support on | `rankmath/v1/updateMeta` (authenticated) |
| AIOSEO | `aioseo_head_json`, `aioseo_meta_data` | Not through `wp/v2` meta |
| SiteSEO | None | None |
| SureRank | `surerank/v1/post/seo-settings` (authenticated) | Same route |
| SEOPress | All `_seopress_*` meta registered on every post type | Same meta via `wp/v2` |
| The SEO Framework | None | None |
| Slim SEO | `slim_seo` meta on posts and pages (registered during REST requests) | Same meta via `wp/v2`, authenticated |

When a field is not writable at the current level, the skill produces the dry-run diff and tells the user where to apply it in wp-admin. It does not look for a back door.
