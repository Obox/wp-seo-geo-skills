# Attribution

This pack adapts workflows from three open-source repositories. Their licenses
were checked on 2026-10-15 against the commits listed below. Re-check them
before each release, because upstream repositories can change license.

| Upstream | Commit audited | License | Copyright | License text |
|---|---|---|---|---|
| [zubair-trabzada/geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude) | `989cae01e8ebbc42a9ec798eb9e7cb423f5ec89c` (2026-10-05) | MIT | Copyright (c) 2026 Zubair Trabzada | [`LICENSES/MIT-geo-seo-claude.txt`](LICENSES/MIT-geo-seo-claude.txt) |
| [nowork-studio/notfair-plugin](https://github.com/nowork-studio/notfair-plugin) | `9afd332f421d58498ddac4fc3b41bbcd66ebe513` (2026-10-14) | MIT | Copyright (c) 2026 Toprank Contributors | [`LICENSES/MIT-notfair-plugin.txt`](LICENSES/MIT-notfair-plugin.txt) |
| [aaron-he-zhu/aaron-marketing-skills](https://github.com/aaron-he-zhu/aaron-marketing-skills), `seo-geo/` discipline only | `d86ad032ecc013da5b82f66af39d8371b3068c10` (2026-10-15) | Apache-2.0 | Copyright 2024 Aaron He Zhu | [`LICENSES/Apache-2.0-aaron-marketing-skills.txt`](LICENSES/Apache-2.0-aaron-marketing-skills.txt) |

None of the three repositories ships a `NOTICE` file, so there is no NOTICE
content to carry forward under Apache-2.0 section 4(d).

## How the licenses combine

- The pack's own license is MIT ([`LICENSE`](LICENSE)). MIT material from
  geo-seo-claude and notfair-plugin can be redistributed under MIT as long as
  the copyright notices above stay with it.
- Apache-2.0 material cannot be relicensed as MIT. Any file in this pack that
  includes or adapts text from aaron-marketing-skills is distributed under
  Apache-2.0. Such a file:
  - sets `license: Apache-2.0` in its front matter;
  - carries a "Derived from" notice naming the upstream file and stating the
    changes made, as required by Apache-2.0 section 4(b).
- MIT text can be included inside an Apache-2.0 file, so a skill that merges
  MIT and Apache-2.0 sources is distributed as Apache-2.0.
- Nothing in this pack uses the upstream trademarks or product names to endorse
  the pack.

## What was not copied

- The paid-community promotion in the geo-seo-claude README (Skool "AI Workshop
  Community") and any agency-pricing or monetization copy.
- notfair-plugin's hosted NotFair MCP connector, its `wordpress` skill (which
  only operates through that connector), and every paid-ads, Google Ads, Meta
  Ads, GoHighLevel, and upgrade skill.
- geo-seo-claude's CRM dashboard, client proposal, prospecting, PDF report,
  and white-label tooling.
- aaron-marketing-skills disciplines other than `seo-geo`, and its
  `memory`, `hooks`, and marketplace packaging.

## Per-file provenance

[`docs/skill-inventory.md`](docs/skill-inventory.md) records the decision
(keep, merge, rewrite for WordPress, or drop) for every upstream SEO and GEO
skill. The table below lists every file in this pack that contains adapted
upstream material, and its resulting license.

| Pack file | Adapted from | License | Changes |
|---|---|---|---|
| `skills/wp-seo-page/SKILL.md` | aaron `seo-geo/tune/on-page-seo-checker`, `seo-geo/tune/content-quality-auditor`; notfair `seo-page`, `image-seo` | Apache-2.0 | Rewritten for WordPress: stored vs rendered meta, H1 ownership, product checks, guarded writes; scores, CORE-EEAT scan, connectors removed |
| `skills/wp-meta-optimizer/SKILL.md` | aaron `seo-geo/implement/serp-markup-builder` (meta mode); notfair `meta-tags-optimizer`, `sxo` | Apache-2.0 | Template vs per-page decisions per suite, WooCommerce rules, click-through check, writes through `seo_meta.php`; A/B testing and HTML templates removed |
| `skills/wp-seo-audit/SKILL.md` | aaron `seo-geo/tune/technical-seo-checker`; notfair `seo-analysis`, `broken-link-checker`, `hreflang-international`; geo-seo `geo-technical` | Apache-2.0 | WordPress settings, archives, physical files, suite vs core sitemap, schema owners, shop indexation; scoring and connectors removed |
| `skills/wp-schema/SKILL.md` | aaron `seo-geo/implement/serp-markup-builder` (schema mode); notfair `schema-markup-generator`, `local-seo`; geo-seo `geo-schema` | Apache-2.0 | Extends the detected owner's graph through tested filters instead of pasting blocks; duplicate-owner resolution, WooCommerce Product ownership, builder FAQ extraction |
| `skills/wp-keyword-research/SKILL.md` | aaron `seo-geo/survey/keyword-research`, `seo-geo/survey/serp-analysis`; notfair `keyword-research`, `content-planner` | Apache-2.0 | Mapping to existing posts, pages, products, and terms; product vs category cannibalization; tool connectors removed |
| `skills/wp-content-refresh/SKILL.md` | aaron `seo-geo/implement/content-writer` (update mode), `seo-geo/tune/content-quality-auditor`; notfair `content-writer`, `competitor-pages`; geo-seo `geo-content` | Apache-2.0 | Builder-aware extraction and exact-match edits, WooCommerce description paths, dry-run and rollback; CORE-EEAT profile and draft-from-scratch removed |
| `skills/wp-internal-links/SKILL.md` | aaron `seo-geo/tune/site-structure-optimizer`; notfair `broken-link-checker` | Apache-2.0 | Editorial, listing, and chrome link split, WordPress object mapping, `add_link` writes; external link checks removed |
| `skills/wp-sitemap-robots/SKILL.md` | notfair `sitemap-audit`; geo-seo `geo-crawlers` | MIT | Suite vs core sitemaps, physical vs virtual robots.txt, per-suite editors, post type and taxonomy coverage |
| `skills/wp-seo-drift/SKILL.md` | notfair `seo-drift`; geo-seo `geo-compare` | MIT | Baseline adds stored suite values, settings, sitemap membership; cascades collapsed |
| `skills/wp-ecommerce-seo/SKILL.md` | notfair `ecommerce-seo`, `image-seo` | MIT | WooCommerce catalog, Product schema ownership, per-suite catalog indexation, facets and pagination checks through `shop_audit.py`; description and alt writes through the shop adapter; commerce data read-only; platform-agnostic advice, scores, and connectors removed |
| `skills/wp-geo-audit/SKILL.md` | geo-seo `geo-audit`, `geo-report` | MIT | Six weighted categories kept; scored only where measured and renormalized; brand and platform from observed panel data; WordPress technical weights and per-owner routing; subagents replaced by sequential scripts |
| `skills/wp-geo-citability/SKILL.md` | aaron `seo-geo/implement/geo-content-optimizer`; geo-seo `geo-citability`, `geo-content`, `geo-platform-optimizer`; notfair `geo-optimizer` | Apache-2.0 | Passage dimensions, weights, and 134-167 word window kept; builder-aware extraction with edit paths, WooCommerce product zones, draft mode, fan-out mapping, guarded writes, no-fabrication rule |
| `skills/wp-ai-crawlers/SKILL.md` | aaron `seo-geo/tune/technical-seo-checker` (LLM crawler reference); geo-seo `geo-crawlers` | Apache-2.0 | Crawler list re-verified and classified by purpose; RFC 9309 matching, page and header directives, user-agent probe, Cloudflare managed robots; policy drafts written through the suite's robots editor |
| `skills/wp-llmstxt/SKILL.md` | geo-seo `geo-llmstxt`, `scripts/llmstxt_generator.py` | MIT | Generated from WordPress sitemap, post types, and taxonomies; generator ownership (Rank Math virtual, Yoast and AIOSEO physical); link and noindex checks; shop catalog section; suite toggles instead of file writes |
| `skills/wp-geo-measurement/SKILL.md` | aaron `seo-geo/evaluate/rank-tracker`, `seo-geo/evaluate/offsite-signal-analyzer`; geo-seo `geo-brand-mentions`, `geo-compare`, `geo-platform-optimizer` | Apache-2.0 | Fixed prompt panel, manual or connector collection, share of citation, competitor gaps, fan-out prompts, AI-referral classification; third-party scanning and backlink analysis removed |
| `references/schema-templates/*.json` | geo-seo `schema/*.json` | MIT | Unchanged copies |

`skills/wp-detect`, `skills/wp-migration-check`, every file under `references/` other than `schema-templates/*.json`, and every script under `scripts/` are original to this pack (MIT). The Python scripts are stdlib rewrites; none copies upstream code.

<!-- provenance-table -->
