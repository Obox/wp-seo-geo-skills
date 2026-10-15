# Upstream skill inventory

Every SEO and GEO skill found in the three upstream repositories, with the
decision taken for this pack. Audited on 2026-10-15 at the commits listed in
[`ATTRIBUTION.md`](../ATTRIBUTION.md).

Decisions:

- **Rewrite for WP**: becomes a pack skill with WordPress detection, adapters,
  and the safety layer. Upstream method is kept; upstream wording is not
  assumed to be WordPress-correct.
- **Merge**: its useful parts move into another pack skill or reference.
- **Drop**: not ported in v1. The reason is given.

The aaron-marketing-skills folders are named `survey`, `implement`, `tune`, and
`evaluate`. The plan calls this the research, build, tune, evaluate flow.

## zubair-trabzada/geo-seo-claude (MIT)

| Upstream skill | Decision | Pack destination | Notes |
|---|---|---|---|
| `geo` (router) | Merge | `AGENTS.md` | The pack's intent router replaces it. |
| `geo-audit` | Rewrite for WP | `wp-geo-audit` | Keeps the weighted category model. The technical category adds WordPress weights. Subagent fan-out becomes sequential skill calls so it works in every host. |
| `geo-citability` | Rewrite for WP | `wp-geo-citability` | Passage scoring runs on builder-aware extracted text instead of raw HTML only. |
| `geo-content` | Merge | `wp-geo-citability`, `wp-content-refresh` | The E-E-A-T and structure checks feed citability scoring and the refresh brief. |
| `geo-crawlers` | Rewrite for WP | `wp-ai-crawlers`, `wp-sitemap-robots` | The crawler list and access map are kept. Rules are written through the SEO suite's robots editor, not a raw file. |
| `geo-llmstxt` | Rewrite for WP | `wp-llmstxt` | Generated from the WordPress sitemap, post types, and taxonomies. Adds how to serve it on WordPress. |
| `geo-schema` | Merge | `wp-schema` | The JSON-LD templates move to `references/schema-templates/`. |
| `geo-technical` | Merge | `wp-seo-audit` | SSR, security header, and AI-crawler checks become audit sections. |
| `geo-brand-mentions` | Merge | `wp-geo-measurement` | Brand Authority scoring is kept. No WordPress dependency. |
| `geo-platform-optimizer` | Merge | `wp-geo-measurement`, `wp-geo-citability` | Per-engine guidance becomes the prompt panel and query fan-out checks. |
| `geo-compare` | Merge | `wp-geo-measurement`, `wp-seo-drift` | Baseline-versus-current deltas. |
| `geo-report` | Merge | `wp-geo-audit` | The report template becomes the audit's output section. |
| `geo-report-pdf` | Drop | | PDF rendering needs pandoc and headless Chrome. The pack outputs Markdown. |
| `geo-proposal` | Drop | | Client proposal and pricing; explicitly out of scope. |
| `geo-prospect` | Drop | | CRM-lite; explicitly out of scope. |
| `geo-update` | Drop | | Replaced by `npx skills add` and plugin updates. |
| `scripts/fetch_page.py` | Rewrite | `scripts/fetch.py` | Stdlib-only rewrite. No requests, BeautifulSoup, or Playwright. |
| `scripts/citability_scorer.py` | Rewrite | `scripts/citability.py` | Same five weighted dimensions, stdlib-only, reads extracted JSON or a URL. |
| `scripts/llmstxt_generator.py` | Rewrite | `scripts/llmstxt.py` | Reads the WordPress sitemap index instead of crawling. |
| `scripts/brand_scanner.py` | Drop | | Calls third-party sites directly; `wp-geo-measurement` documents the manual and connector path. |
| `scripts/crm_dashboard.py`, `scripts/webapp`, `white-label/` | Drop | | Agency tooling. |
| `schema/*.json` | Keep | `references/schema-templates/` | Organization, LocalBusiness, Article author, Product, SoftwareApplication, WebSite. |

## nowork-studio/notfair-plugin (MIT)

| Upstream skill | Decision | Pack destination | Notes |
|---|---|---|---|
| `seo-analysis` | Rewrite for WP | `wp-seo-audit` | Search Console and PageSpeed stay optional inputs. WordPress archive, permalink, attachment, and plugin-conflict checks are added. |
| `seo-page` | Rewrite for WP | `wp-seo-page` | Reads the stored title and meta from the active SEO suite as well as the rendered HTML. |
| `meta-tags-optimizer` | Rewrite for WP | `wp-meta-optimizer` | Writes to the active suite's fields and respects title templates. |
| `schema-markup-generator` | Rewrite for WP | `wp-schema` | Extends the owning system's graph instead of adding a second block. |
| `keyword-research` | Rewrite for WP | `wp-keyword-research` | Clusters are mapped to existing posts, pages, products, and terms. |
| `content-writer` | Rewrite for WP | `wp-content-refresh` | Output goes through the builder adapter for the post. |
| `content-planner` | Merge | `wp-keyword-research` | Striking-distance logic is kept when a Search Console export is supplied. |
| `seo-drift` | Rewrite for WP | `wp-seo-drift` | The baseline adds stored suite meta and sitemap membership. |
| `sitemap-audit` | Rewrite for WP | `wp-sitemap-robots` | Adds suite sitemap versus core `wp-sitemap.xml`, and virtual versus physical robots.txt. |
| `ecommerce-seo` | Rewrite for WP | `wp-ecommerce-seo` | WooCommerce only. Shopify and Magento sections are dropped. |
| `geo-optimizer` | Merge | `wp-geo-citability` | Rewrite-for-citation techniques. |
| `image-seo` | Merge | `wp-seo-page`, `wp-seo-audit`, `wp-ecommerce-seo` | Alt-text coverage through builder adapters and the media library. |
| `broken-link-checker` | Merge | `wp-seo-audit`, `wp-internal-links` | Internal broken links only. |
| `competitor-pages` | Merge | `wp-content-refresh` | The competitor brief becomes an optional refresh input. |
| `hreflang-international` | Merge | `wp-seo-audit` | A detection-level hreflang check only. WPML and Polylang depth is not in v1. |
| `sxo` | Merge | `wp-meta-optimizer` | The click-through section only. |
| `setup-cms` | Rewrite for WP | `references/rest-api-recipes.md` | Application Password setup, WordPress only. Credentials stay in the environment, never in output. |
| `local-seo` | Merge | `wp-schema` | LocalBusiness schema only. Google Business Profile work is not in v1. |
| `backlink-audit` | Drop | | Off-page work with no WordPress-specific behavior. |
| `programmatic-seo` | Drop | | Bulk page generation is outside the v1 write surface. |
| `search-console`, `google-analytics` | Drop | | Hosted NotFair connector. Live data stays an optional input from exports or the user's own connector. |
| `wordpress` | Drop | `references/shared/safety.md` | Works only through the hosted NotFair connector. Its read, approve, apply once, and read-back pattern is kept in the safety layer. |
| `gemini` | Drop | | Cross-model review; explicitly dropped. |
| `gohighlevel` | Drop | | CRM. |
| `google-ads*`, `meta-ads*`, `paid-ads*` (19 skills) | Drop | | Paid ads. |
| `upgrade` | Drop | | Vendor plugin updater. |
| `seo/shared/*.md` | Merge | `references/shared/output.md`, `references/shared/access-levels.md` | The "missing data is not zero" rule and the URL-only fallback are kept. |
| `seo-analysis/scripts/*` | Drop | | They depend on gcloud and the NotFair server. `cms_detect.py` and `fetch_wordpress_content.py` informed `scripts/wp_fetch.py` and the REST recipes. |

## aaron-he-zhu/aaron-marketing-skills, `seo-geo/` (Apache-2.0)

| Upstream skill | Decision | Pack destination | Notes |
|---|---|---|---|
| `tune/on-page-seo-checker` | Merge | `wp-seo-page` | Heading, keyword-placement, and image checks. |
| `tune/technical-seo-checker` | Merge | `wp-seo-audit`, `wp-ai-crawlers` | Crawl, index, canonical, and redirect checks. Its LLM crawler reference informs the crawler list. |
| `tune/content-quality-auditor` | Merge | `wp-content-refresh`, `wp-seo-page` | A reduced E-E-A-T publish-readiness checklist. The 80-item CORE-EEAT profile is not copied in full. |
| `tune/site-structure-optimizer` | Rewrite for WP | `wp-internal-links` | Orphan and hub-and-spoke analysis over WordPress posts, pages, products, and terms. |
| `implement/serp-markup-builder` | Merge | `wp-schema`, `wp-meta-optimizer` | Rich-result eligibility and title/description rules. |
| `implement/content-writer` | Merge | `wp-content-refresh` | The update mode for decaying content. |
| `implement/geo-content-optimizer` | Merge | `wp-geo-citability` | Citation-readiness rewrites. |
| `survey/keyword-research` | Merge | `wp-keyword-research` | Intent and difficulty prioritization from supplied data. |
| `survey/serp-analysis` | Merge | `wp-keyword-research` | SERP-feature and intent notes only. |
| `evaluate/rank-tracker` | Merge | `wp-geo-measurement` | AI-response checks over time. Classic rank tracking stays an export input. |
| `evaluate/offsite-signal-analyzer` | Merge | `wp-geo-measurement` | The AI-referral traffic part only. Backlink analysis is dropped. |
| `survey/content-gap-analysis` | Drop | | Competitor-relative and tool-dependent; no WordPress-specific behavior. |
| `survey/competitor-analysis` | Drop | | Same reason. |
| `evaluate/domain-authority-auditor` | Drop | | Off-site authority. |
| `evaluate/performance-monitor` | Drop | | Recurring reporting and alerts need a hosted scheduler. |
| `implement/page-play-builder` | Drop | | Programmatic and parasite pages; outside the v1 write surface. |

## Resulting pack skills

| Pack skill | Sources | License |
|---|---|---|
| `wp-detect` | New | MIT |
| `wp-migration-check` | New | MIT |
| `wp-seo-audit` | notfair `seo-analysis`, `broken-link-checker`, `hreflang-international`; geo-seo `geo-technical`; aaron `technical-seo-checker` | Apache-2.0 |
| `wp-seo-page` | notfair `seo-page`, `image-seo`; aaron `on-page-seo-checker`, `content-quality-auditor` | Apache-2.0 |
| `wp-meta-optimizer` | notfair `meta-tags-optimizer`, `sxo`; aaron `serp-markup-builder` | Apache-2.0 |
| `wp-schema` | notfair `schema-markup-generator`, `local-seo`; geo-seo `geo-schema`; aaron `serp-markup-builder` | Apache-2.0 |
| `wp-keyword-research` | notfair `keyword-research`, `content-planner`; aaron `keyword-research`, `serp-analysis` | Apache-2.0 |
| `wp-content-refresh` | notfair `content-writer`, `competitor-pages`; geo-seo `geo-content`; aaron `content-writer`, `content-quality-auditor` | Apache-2.0 |
| `wp-internal-links` | aaron `site-structure-optimizer`; notfair `broken-link-checker` | Apache-2.0 |
| `wp-sitemap-robots` | notfair `sitemap-audit`; geo-seo `geo-crawlers` | MIT |
| `wp-seo-drift` | notfair `seo-drift`; geo-seo `geo-compare` | MIT |
| `wp-ecommerce-seo` | notfair `ecommerce-seo`, `image-seo` | MIT |
| `wp-geo-audit` | geo-seo `geo-audit`, `geo-report` | MIT |
| `wp-geo-citability` | geo-seo `geo-citability`, `geo-content`, `geo-platform-optimizer`; notfair `geo-optimizer`; aaron `geo-content-optimizer` | Apache-2.0 |
| `wp-ai-crawlers` | geo-seo `geo-crawlers`; aaron `technical-seo-checker` LLM crawler reference | Apache-2.0 |
| `wp-llmstxt` | geo-seo `geo-llmstxt` | MIT |
| `wp-geo-measurement` | geo-seo `geo-brand-mentions`, `geo-compare`, `geo-platform-optimizer`; aaron `rank-tracker`, `offsite-signal-analyzer` | Apache-2.0 |
