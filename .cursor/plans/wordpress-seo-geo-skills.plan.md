---
name: WordPress SEO + GEO Skillset
overview: Port the SEO/GEO workflows from geo-seo-claude, notfair-plugin and aaron-marketing-skills into one WordPress-specific Agent Skills pack that understands the most-used SEO plugins (Yoast SEO, Rank Math, All in One SEO, SiteSEO, SureRank, SEOPress, The SEO Framework, and Slim SEO), WooCommerce, Elementor, Bricks Builder, Divi, and the most-used themes (Hello Elementor, Astra, GeneratePress, Kadence, OceanWP, Blocksy, Neve, Flatsome, and Twenty Twenty-Five). Output is a SKILL.md repo installable in Cursor, Claude Code and Codex.
todos:
  - id: p0-license-audit
    content: "Phase 0: Clone the 3 source repos, record license terms and write the attribution file (MIT, MIT, Apache-2.0)"
    status: completed
  - id: p0-skill-inventory
    content: "Phase 0: Inventory every SEO/GEO skill in the sources and map each to keep / merge / drop / rewrite-for-WP"
    status: completed
  - id: p0-verify-stack
    content: "Phase 0: Verify current meta keys, filters and content formats for each plugin, WooCommerce, builder and theme against live docs and a test site (see Verification Matrix)"
    status: completed
  - id: p1-scaffold
    content: "Phase 1: Scaffold the repo layout, shared references and the wp-detect router skill"
    status: completed
  - id: p1-wp-detect
    content: "Phase 1: Build wp-detect (read-only fingerprint of the active SEO suite or generic fallback, WooCommerce, Product-schema owner, builder, theme, versions)"
    status: completed
  - id: p2-seo-adapters
    content: "Phase 2: Build the shared SEO-plugin contract plus adapters for Yoast SEO, Rank Math, All in One SEO, SiteSEO, SureRank, SEOPress, The SEO Framework, and Slim SEO (read/write meta, schema, sitemaps, robots, redirects, free-vs-pro gap). Any other suite uses the generic fallback."
    status: completed
  - id: p2-builder-adapters
    content: "Phase 2: Build Elementor, Bricks and Divi content adapters (heading/structure read, safe text edits, schema/FAQ blocks)"
    status: completed
  - id: p2-theme-adapter
    content: "Phase 2: Build the shared theme contract plus adapters for Hello Elementor, Astra, GeneratePress, Kadence, OceanWP, Blocksy, Neve, Flatsome, and Twenty Twenty-Five. Divi and Bricks theme SEO stays in their builder adapters. Any other theme uses the generic fallback."
    status: completed
  - id: p2-woocommerce-adapter
    content: "Phase 2: Build the WooCommerce adapter (product and category reads, schema ownership, sitemap and cart/checkout indexation, description-only writes)"
    status: completed
  - id: p3-port-core-skills
    content: "Phase 3: Port core SEO skills (audit, page, titles/meta, schema, keyword research, content refresh, internal links, drift), each branching through the WooCommerce adapter when a shop is detected"
    status: completed
  - id: p3-port-ecommerce
    content: "Phase 3: Port wp-ecommerce-seo from notfair ecommerce-seo (product and category meta, Product schema ownership, out-of-stock and hidden catalog indexation, cart/checkout/account, gallery alt)"
    status: completed
  - id: p3-port-geo-skills
    content: "Phase 3: Port GEO skills (citability, AI crawlers, llms.txt, brand mentions, fan-out, measurement)"
    status: completed
  - id: p4-safety
    content: "Phase 4: Add safety layer (backup check, dry-run diffs, staging-first, rollback notes, no destructive builder-data writes, WooCommerce price/stock/SKU/variation fields read-only)"
    status: completed
  - id: p5-evals
    content: "Phase 5: Build eval fixtures (priority stack combos for Rank Math and Yoast, plus a read and dry-run fixture for every other first-class SEO plugin) and a pass/fail rubric per skill"
    status: completed
  - id: p6-package
    content: "Phase 6: Package for npx skills add, Cursor plugin, Claude Code plugin; write README, CHANGELOG, CONTRIBUTING"
    status: in_progress
isProject: false
---

# WordPress SEO + GEO Skillset: Porting Plan

## 1. Goal and scope

Build one open-source skill pack, working name `wp-seo-geo-skills`, that takes the best workflows from three upstream repos and makes them WordPress-native.

**Upstream sources**

| Source | License | Take from it |
|---|---|---|
| zubair-trabzada/geo-seo-claude | MIT | GEO audit orchestration, citability scoring, AI crawler checks, llms.txt, brand mentions, schema templates, report generation |
| nowork-studio/notfair-plugin | MIT | SEO skills (seo-analysis, seo-page, meta-tags-optimizer, schema-markup-generator, content-planner, seo-drift, sitemap-audit, local-seo, ecommerce-seo, image-seo, backlink-audit), the WORKFLOW.md + references + evals structure, read-before-write safety model |
| aaron-he-zhu/aaron-marketing-skills (seo-geo discipline) | Apache-2.0 | Research to build to tune to evaluate flow, geo-content-optimizer, content-quality-auditor, serp-markup-builder, rank-tracker |

**Target WordPress stack (must support)**

- SEO plugins, first-class: Yoast SEO, Rank Math, All in One SEO, SiteSEO, SureRank, SEOPress, The SEO Framework, and Slim SEO. Any other suite still fingerprints through the generic fallback.
- Commerce: WooCommerce (products, product categories, product schema, catalog indexation)
- Page builders: Elementor, Bricks Builder, Divi
- Themes, first-class: Hello Elementor, Astra, GeneratePress, Kadence, OceanWP, Blocksy, Neve, Flatsome, and Twenty Twenty-Five. Divi and Bricks are first-class too, covered by their builder adapters. Any other theme still fingerprints through the generic fallback.

**Out of scope for v1**: paid-ads skills, CRM skills, multisite network admin, and WooCommerce extensions that are not core (subscriptions, bookings, and third-party filter or product-add-on plugins). `wp-detect` only flags an extension when it changes the product post type or who emits Product schema.

**Non-goals**: do not depend on any hosted service. Every skill must work from a URL, a WP-CLI session, the WP REST API, or exported files. Live-data connectors (Search Console, GA4) stay optional.

## 2. Principles

1. **Detect first, then branch.** No skill assumes a stack. Every skill starts by reading the `wp-detect` fingerprint.
2. **Read-only by default.** Writing is a separate, explicitly requested step with a diff shown first.
3. **One SEO plugin owns SEO output.** Never let two systems emit titles, canonicals or schema. Conflicts are reported, not silently fixed.
4. **Never rewrite builder data blindly.** Elementor, Bricks and Divi store layout as structured data. Edits go through the narrowest possible path and are validated before saving.
5. **Staging and backup gate.** Writes require a stated backup or staging confirmation.
6. **Uncertain facts are verified, not asserted.** Anything in the Verification Matrix is checked against current docs and a real test site before it ships in a skill.
7. **One system owns Product schema.** WooCommerce, the SEO plugin, and the theme must not all emit Product or Offer JSON-LD. The audit names the owner. It does not turn a module off unless that was explicitly requested.
8. **Commerce data is read-only.** Price, stock, SKU, attributes, variations, and orders are context for indexation and schema. They are never write targets.

## 3. Repository layout

```
wp-seo-geo-skills/
  AGENTS.md                     # intent -> skill router (Cursor/Codex)
  README.md
  ATTRIBUTION.md                # upstream licenses and what was adapted
  skills/
    wp-detect/SKILL.md
    wp-seo-audit/SKILL.md
    wp-seo-page/SKILL.md
    wp-meta-optimizer/SKILL.md
    wp-schema/SKILL.md
    wp-keyword-research/SKILL.md
    wp-content-refresh/SKILL.md
    wp-internal-links/SKILL.md
    wp-sitemap-robots/SKILL.md
    wp-seo-drift/SKILL.md
    wp-geo-audit/SKILL.md
    wp-geo-citability/SKILL.md
    wp-ai-crawlers/SKILL.md
    wp-llmstxt/SKILL.md
    wp-geo-measurement/SKILL.md
    wp-migration-check/SKILL.md   # leftover meta across SEO suites; full map for Yoast <-> Rank Math
    wp-ecommerce-seo/SKILL.md     # products, categories, Product schema, catalog indexation
    wp-full-audit/SKILL.md        # one SEO + GEO report; blitz, guided, review, strict
  references/
    plugins/contract.md           # get_seo_meta, set_seo_meta, get_schema, get_robots
    plugins/yoast.md
    plugins/rankmath.md
    plugins/aioseo.md
    plugins/siteseo.md
    plugins/surerank.md
    plugins/seopress.md
    plugins/seo-framework.md
    plugins/slim-seo.md
    plugins/generic.md            # fallback for every other SEO suite
    plugins/woocommerce.md
    builders/elementor.md
    builders/bricks.md
    builders/divi.md
    themes/contract.md            # shared detect / schema / breadcrumb / hooks rules
    themes/hello-elementor.md
    themes/astra.md
    themes/generatepress.md
    themes/kadence.md
    themes/oceanwp.md
    themes/blocksy.md
    themes/neve.md
    themes/flatsome.md
    themes/block-themes.md        # Twenty Twenty-Five and older bundled block themes
    themes/generic.md             # fallback for every theme without its own file
    wp-cli-recipes.md
    rest-api-recipes.md
    schema-templates/             # JSON-LD, reused from geo-seo-claude
  scripts/                        # read-only helpers (fetch, score, diff)
  evals/                          # fixtures + rubrics
  .cursor/rules/wp-seo-geo.mdc    # always-on guardrails for Cursor
```

Each skill follows the Agent Skills spec: a folder with `SKILL.md` (YAML `name` + `description`), plus optional `references/` and `scripts/`.

## 4. Skill-by-skill port map

### 4.1 New WordPress-only skills

| Skill | Purpose | Notes |
|---|---|---|
| `wp-detect` | Fingerprints the site: active SEO suite or generic fallback, WooCommerce and Product-schema owner, builder, theme/child theme, versions, caching and sitemap sources | Read-only. Output is a small JSON block every other skill consumes. Flags two SEO suites, theme-schema, and duplicate Product-schema conflicts |
| `wp-migration-check` | Compares stored SEO meta when a site has moved between suites, or still has leftover meta from the previous one | Full key map for Yoast and Rank Math. Shared-field comparison (title, description, canonical, robots, social) for leftover meta from the other first-class plugins. Include products and product categories when WooCommerce is active. Reporting is the v1 job; applying a migration is a write and uses the safety layer |
| `wp-ecommerce-seo` | Product and catalog SEO for WooCommerce shops | Ported from notfair `ecommerce-seo`. Loads only when `wp-detect` reports WooCommerce. See section 5.4 |
| `wp-full-audit` | One SEO and GEO report, plus a queue an agent can keep executing | Runs the other skills read-only. Modes: `blitz` (apply reversible mechanical fixes after one backup confirmation), `guided` (draft, then one approved batch at a time), `review` (default; list fixes and wait), `strict` (a person answers every item before any draft). Served to Cursor and Claude through `scripts/mcp_server.py` (`wp_seo_geo_audit`). Contract in `references/shared/full-audit.md` |

### 4.2 Ported from upstream

| WP skill | Ported from | WordPress-specific changes |
|---|---|---|
| `wp-seo-audit` | notfair `seo-analysis`, aaron `technical-seo-checker`, geo-seo `geo-technical` | Add WP checks: permalink structure, pagination, taxonomy and author archives, attachment pages, noindex on thin archives, plugin conflicts. On shops, delegate catalog checks to `wp-ecommerce-seo` |
| `wp-seo-page` | notfair `seo-page`, aaron `on-page-seo-checker` | Read the real title/meta from the active SEO plugin, not just rendered HTML. Product pages also read short description, gallery alt, and which system emitted Product schema |
| `wp-meta-optimizer` | notfair `meta-tags-optimizer`, `seo-title-optimization` ideas | Write to the active plugin's fields, honor title templates and variables, including product and product-category templates |
| `wp-schema` | notfair `schema-markup-generator`, geo-seo `geo-schema`, aaron `serp-markup-builder` | Extend the owning system's schema graph rather than injecting a second block. On products, extend Product/Offer only after `wp-detect` names the owner |
| `wp-keyword-research` | notfair `keyword-research`, aaron `keyword-research` | Map clusters to existing posts, pages, products, and taxonomies. Flag cannibalization between a product and its category |
| `wp-content-refresh` | notfair `content-writer`, aaron `content-writer`, Illyism-style refresh | Output goes into the builder-appropriate format (see section 5). Product edits are limited to the long description, short description, and category description |
| `wp-internal-links` | aaron `site-structure-optimizer` | Suggest links; apply only to classic/Gutenberg content or via builder adapter. On shops, prefer category-to-product and product-to-category links over related-product widgets |
| `wp-sitemap-robots` | notfair `sitemap-audit`, geo-seo `geo-crawlers` | Check plugin sitemap vs WP core sitemap, robots.txt virtual file vs physical file. On shops, check product and product-taxonomy membership and cart, checkout, and account exclusion |
| `wp-seo-drift` | notfair `seo-drift` | Baseline of plugin meta, canonicals, robots, sitemap membership. Include product and product-category baselines when WooCommerce is active |
| `wp-geo-audit` | geo-seo `geo-audit` orchestrator | Keep the weighted scoring model; add WP-specific technical weights |
| `wp-geo-citability` | geo-seo `geo-citability` | Passage scoring on rendered text, with builder-aware extraction. Product pages score spec, FAQ, and comparison passages separately from the short description |
| `wp-ai-crawlers` | geo-seo `geo-crawlers` | Generate robots.txt rules through the active suite's editor when it has one. When it does not, report the virtual file and leave it in place |
| `wp-llmstxt` | geo-seo `geo-llmstxt` | Generate from WP sitemap and taxonomies; document how to serve it (physical file vs rewrite). Shops add a catalog section built from indexable products and categories |
| `wp-geo-measurement` | geo-seo `geo-brand-mentions` plus measurement ideas | Prompt panel, share-of-citation tracking; no WP dependency |

Explicitly dropped: paid-ads, CRM, Gemini cross-review, client proposal/CRM-lite skills, `linkdr`-style vendor skills.

## 5. Stack adapters (the core of the work)

Each adapter is a `references/*.md` file that every ported skill loads after `wp-detect`. An adapter must answer, for its target: how to **detect**, how to **read**, how to **write safely**, how to **avoid conflicts**, and what to **never do**.

### 5.1 SEO plugins

The supported set is the full SEO suites with a large install base, using WordPress.org active-install figures as of October 2026. Yoast SEO is at 10M+, Rank Math at 4M+, and All in One SEO at 2M+. SiteSEO is at 500K+, SureRank and SEOPress at 300K+, and The SEO Framework at 200K+. Slim SEO is at 70K+ and is included because it is a complete suite used on the same performance-theme sites this pack already supports.

Cache plugins, link checkers, and companion analyzers are not SEO suites, even when they carry an SEO tag. LiteSpeed Cache, ACF Content Analysis for Yoast, and Redirection do not get adapters. `wp-detect` may note a standalone redirect plugin as the redirect owner when the active suite has no redirect module.

Every suite file implements `references/plugins/contract.md`:

- Detect the plugin file, version, and whether a pro add-on is active.
- Implement `get_seo_meta`, `set_seo_meta`, `get_schema`, and `get_robots` for title, description, focus keyword, canonical, robots, and social fields.
- Document exact meta keys and the REST and WP-CLI paths. Record any custom table that must be rebuilt after a direct meta write.
- Name the schema extension point. Skills extend that graph. They do not inject a second Article, Organization, or Product block.
- Say which system serves the sitemap and how core sitemaps are disabled.
- Say how robots.txt is edited. Use the suite's editor when it has one. Leave a virtual robots.txt in place when the suite has no file editor.
- Say where redirects live, and whether that module is pro-only. Skills skip pro-only fields when the add-on is inactive.
- Document title-template variables, including product and product-category templates when the suite has them.
- Record the free-versus-paid gap for product schema. Ownership rules live in `references/plugins/woocommerce.md`.

If two suites are active, stop and report. Skills call the active suite's interface and no other.

Per-plugin files record only the delta. Treat every delta as a hypothesis until its Verification Matrix row is filled in.

| Plugin | File | What the adapter must resolve |
|---|---|---|
| Yoast SEO | `plugins/yoast.md` | Indexables table, and whether a meta write needs an indexable rebuild. Redirects are Premium. Product fields in free Yoast versus the Yoast WooCommerce SEO add-on. |
| Rank Math | `plugins/rankmath.md` | Module toggles. Free WooCommerce module and where it takes over Product schema and the product sitemap. |
| All in One SEO | `plugins/aioseo.md` | Its own post table, if a meta write must refresh that table. Which product, schema, sitemap, and redirect features are free versus Pro. |
| SiteSEO | `plugins/siteseo.md` | Confirm it is a full suite (title, canonical, schema, sitemap) before the adapter is marked done. Its install count is high and its public review count is low, so Phase 0 checks scope first. If it is only a partial meta pack, it moves to `generic.md`. |
| SureRank | `plugins/surerank.md` | Brainstorm Force's lighter suite, common next to Astra. Which of meta, schema, sitemap, robots, and redirects it actually stores. |
| SEOPress | `plugins/seopress.md` | White-label setting so reports name the real plugin. Pro-only redirects and any pro-only schema or WooCommerce fields. |
| The SEO Framework | `plugins/seo-framework.md` | Automated titles and the smaller set of per-post overrides. Which features require the paid extensions. |
| Slim SEO | `plugins/slim-seo.md` | Automated meta and schema. The exact keys a manual override uses, so a write does not fight the automation. |

**Generic fallback** (`references/plugins/generic.md`) covers every other suite, including Squirrly, SmartCrawl, and SEO SIMPLE PACK. `wp-detect` records the plugin and version, reads rendered title, canonical, robots, and JSON-LD types, and reports a conflict if that output overlaps the active suite. It does not invent meta keys or a write path.

### 5.2 Page builders

**Elementor** (`references/builders/elementor.md`)
- Content lives in post meta as JSON, not in `post_content`. Extraction must walk the element tree for headings, text editors, FAQ/accordion and image widgets.
- Safe edit path: prefer Elementor's own export/import or API; never string-replace inside the stored JSON without validating it parses and round-trips.
- Heading hierarchy: read each heading widget's tag setting, not its visual size.
- Regenerate CSS/cache after edits.

**Bricks Builder** (`references/builders/bricks.md`)
- Content is stored as structured element arrays in post meta. Same extraction and write-safety rules as Elementor.
- Heading tag and text are element settings; document how dynamic data tags appear so they are not "fixed" by mistake.
- Bricks is the theme as well as the builder. It has no native SEO layer, so it relies on the SEO plugin. Confirm and document the integration surface. Theme-level schema and breadcrumb checks for Bricks live in this file and follow `references/themes/contract.md`.

**Divi** (`references/builders/divi.md`)
- Historically stored as shortcodes in `post_content`; Divi 5 changed the storage model. Detect which format the site uses before any read or write.
- Heading module title level and text modules are the SEO-relevant parts.
- Divi's built-in SEO options in theme settings can conflict with an SEO plugin; the audit must detect and report this. Those theme-level checks live in this file and follow `references/themes/contract.md`.

**Builder adapter contract**
- `extract_structure(post)` returns an ordered list of headings (level, text), body text, images with alt, links, FAQ-like blocks.
- `apply_text_edits(post, edits)` returns a diff, with a mandatory dry-run before any save.
- Anything outside text, alt text and heading-level edits is out of scope for v1.

### 5.3 Themes

The supported set is the themes people actually run, using WordPress.org active-install buckets and live-site detections as of September 2026. Twenty Twenty-Five, Hello Elementor, and Astra are the only themes in the 1M+ install bucket. Kadence and GeneratePress are at 500K+, OceanWP at 400K+, Blocksy at 300K+, and Neve at 200K+. Among themes sites choose on purpose, live-site counts put Hello Elementor and Astra first, then GeneratePress, OceanWP, Kadence, and Blocksy. Divi is already in the builder set. Flatsome is included because it is the leading commercial shop theme and WooCommerce is in v1.

Every theme file implements `references/themes/contract.md`:

- Detect parent stylesheet, child theme, and version.
- Report schema and breadcrumbs the theme emits, and the supported way to turn the theme side off so the SEO plugin owns that output.
- Say where a GEO or schema snippet can go: a child theme, a documented hook, or the builder's header and footer. Parent theme files stay untouched.
- List the performance settings that affect Core Web Vitals (fonts, CSS, lazy loading) and how to read them. Reading is in scope. Changing those settings is out of scope unless the user asks.
- Recommend a child theme for any code change.

Per-theme files record only the delta. Treat every delta as a hypothesis until its Verification Matrix row is filled in.

| Theme | File | What the adapter must resolve |
|---|---|---|
| Hello Elementor | `themes/hello-elementor.md` | Blank theme. Header and footer usually live in Elementor Theme Builder, so content extraction uses the Elementor adapter. Confirm the theme emits no schema of its own. Hello Biz uses this contract until a real difference is verified. |
| Astra | `themes/astra.md` | Breadcrumb and schema modules that can duplicate the SEO plugin. Customizer settings for fonts, CSS, and lazy loading. |
| GeneratePress | `themes/generatepress.md` | Hooks available for snippets. Whether premium Elements own the header and footer. Confirm default schema output. |
| Kadence | `themes/kadence.md` | Header builder, breadcrumb output, and any schema toggle. |
| OceanWP | `themes/oceanwp.md` | Theme-panel SEO, breadcrumbs, and schema. This is a likely conflict surface; confirm it before describing the disable path. |
| Blocksy | `themes/blocksy.md` | Customizer breadcrumbs and schema. |
| Neve | `themes/neve.md` | Hooks and performance options. Confirm schema and breadcrumb toggles. |
| Flatsome | `themes/flatsome.md` | Shop theme. Product and category layout often lives in UX Builder, which is outside the Elementor, Bricks, and Divi adapters. v1 reads Flatsome content from rendered HTML plus the product excerpt and post content. UX Builder data is read-only. Detect theme SEO options. |
| Twenty Twenty-Five | `themes/block-themes.md` | Current bundled block theme. Header and footer are template parts. Snippets go in a child theme or a block pattern. The same contract covers older bundled block themes. Classic bundled themes (Twenty Twenty-One, Twenty Twenty, Twenty Seventeen, and older) use `generic.md`. |
| Divi, Bricks | builder files | Theme-level schema, breadcrumbs, and SEO options stay in `builders/divi.md` and `builders/bricks.md`. Both still follow the theme contract. |

**Generic fallback** (`references/themes/generic.md`) covers every other theme, including Avada, WoodMart, Storefront, and unknown children. `wp-detect` records parent, child, and version, inspects rendered HTML for theme schema and breadcrumbs, and reports conflicts. It does not invent a write path for that theme.

### 5.4 WooCommerce

**WooCommerce** (`references/plugins/woocommerce.md`) is in v1, not a later hook. When `wp-detect` reports WooCommerce, every SEO and GEO skill loads this adapter after the SEO-plugin adapter. Sites without WooCommerce skip it.

The cells below are hypotheses until the Verification Matrix is filled in. Do not treat plugin behavior as confirmed.

**Detect**
- WooCommerce active, version, shop page, and whether products and product categories are public.
- Who emits Product schema: WooCommerce core structured data, or the active SEO suite. Record the free-versus-paid gap for that suite, including Yoast SEO versus the Yoast WooCommerce SEO add-on. Skills skip add-on fields when the add-on is inactive.
- Which builder, if any, owns the product and category templates.

**Read**
- Product name, slug, short description, long description, gallery images and alt text, categories, and tags.
- SKU, identifiers, price, stock status, catalog visibility, and variation count as read-only context for indexation and schema. Never as copy to rewrite.
- Product category and tag name, description, parent, and published product count.
- SEO-plugin fields for products and product taxonomies through `get_seo_meta`.
- Rendered title, canonical, robots, and JSON-LD types on the product, category, shop, cart, checkout, and account URLs.
- Sitemap membership for products and product taxonomies.

**Write safely**
- Allowed targets: SEO-plugin fields on products and product taxonomies; long description; short description; product category description; gallery and content image alt; heading level inside description content.
- Description content that a builder owns goes through that builder's `apply_text_edits` path.
- Dry-run first. Price, regular and sale price, stock, SKU, global unique ID, attributes, variations, and orders are never written.
- Category description edits use the term description path.

**Conflicts to report**
- More than one of WooCommerce, the SEO plugin, and the theme emitting Product, Offer, AggregateRating, or Review JSON-LD.
- The shop page and a product category competing for the same primary query.
- Indexable cart, checkout, account, or product-search URLs.
- Out-of-stock or hidden-catalog products still in the sitemap.
- Faceted or filter URLs. Document core shop behavior only. Site-specific filter plugins are out of scope; name them and stop.

**Never**
- Disable WooCommerce structured data or an SEO plugin's product module unless the user explicitly asks.
- noindex a product or category inside a bulk thin-content pass without listing those IDs in the dry-run.
- Treat a variation URL as its own page to retitle.
- Bulk-edit product meta with a looser batch limit than posts. Product writes use a tighter cap, set in the safety layer.

**`wp-ecommerce-seo`**, ported from notfair `ecommerce-seo`, is the shop-specific skill:
- Product and category title and meta templates, including the active plugin's variables.
- Product schema ownership, and missing offer or identifier fields the active owner can already express.
- Out-of-stock, hidden, and private catalog indexation.
- Thin category archives and category pagination.
- Cart, checkout, account, and product-search robots.
- Category-to-product internal links.
- Gallery image alt.
- Product passages for `wp-geo-citability`, and the catalog section for `wp-llmstxt`.

## 6. WordPress access layer

Skills must work at three access levels and degrade gracefully:

1. **URL only**: fetch rendered HTML, robots.txt, sitemaps, llms.txt. Audit only.
2. **WP-CLI / SSH or local dev site**: read post meta and options, run searches, flush caches. Preferred for bulk work.
3. **REST API with an Application Password**: read/update posts and meta that are exposed. Document which SEO fields are not exposed by default and how to handle that.

`references/wp-cli-recipes.md` and `references/rest-api-recipes.md` hold copy-paste, read-only-first recipes. Credentials never appear in skill output or reports.

## 7. Safety layer (Phase 4)

- A global preflight step in every write-capable skill: stack detected, backup/staging confirmed, scope (post IDs) stated.
- Dry-run diff before every write, with before/after values.
- Batch size limits and a stop-on-first-error rule.
- No deletion, no bulk search-replace on builder meta, no editing parent theme or plugin files.
- No writes to WooCommerce price, stock, SKU, identifier, attribute, variation, or order data. Product and category text edits use a tighter batch cap than posts.
- Rollback note emitted with every write (what changed, how to revert).
- `.cursor/rules/wp-seo-geo.mdc` encodes these as always-on rules so they hold even when a skill is not loaded.

## 8. Verification Matrix (Phase 0, must pass before shipping)

I have not verified the items below against current docs. Treat every cell as a hypothesis to confirm on a real test site with current plugin versions.

| Item | Question to answer | Evidence needed |
|---|---|---|
| SEO plugin contract | For each first-class suite (Yoast SEO, Rank Math, All in One SEO, SiteSEO, SureRank, SEOPress, The SEO Framework, Slim SEO): meta keys and REST exposure for title, description, focus keyword, canonical, robots, and schema; sitemap owner; robots editor; redirect module and whether it is pro-only | WP-CLI read of a test post, plugin docs, and a frontend check. Link the evidence from the plugin file. SiteSEO must first be confirmed as a full suite |
| SEO storage quirks | Whether a direct meta write must refresh a custom table (Yoast indexables, and the equivalent in any other suite that has one) | Before-and-after frontend check on a test post |
| Schema extension points | Supported filters or hooks for each suite's schema graph | Plugin developer docs |
| Elementor storage | Meta key(s) holding the element JSON, safe write and cache regeneration path | Test site experiment + Elementor developer docs |
| Bricks storage | Meta key(s) and element schema for headings and text | Test site experiment + Bricks docs |
| Divi format | Shortcode vs Divi 5 storage, and how to detect each | Test both versions |
| Theme schema and breadcrumbs | For each first-class theme (Hello Elementor, Astra, GeneratePress, Kadence, OceanWP, Blocksy, Neve, Flatsome, Twenty Twenty-Five, Divi, Bricks): what schema and breadcrumbs it emits by default, and the supported way to leave the SEO plugin as the only owner | That theme's docs plus a frontend inspection. Link the evidence from the theme file |
| Sitemap ownership | Which system serves sitemap.xml per plugin and how core sitemaps are disabled | Frontend + plugin settings |
| Robots handling | Virtual vs physical robots.txt and how each plugin edits it | Test site |
| WooCommerce schema owner | Who emits Product, Offer, and Review JSON-LD by default in WooCommerce core, and under each first-class SEO suite. Which of those features are free versus a paid add-on. How to leave exactly one owner enabled | Test shop frontend JSON-LD plus each plugin's developer docs |
| Product and category SEO fields | Which title, description, canonical, and robots values live on the product, and which live on `product_cat`, including REST and WP-CLI exposure | WP-CLI read of a simple product, a variable product, and a category, then a frontend check |
| Catalog indexation | Default robots and sitemap membership for products, out-of-stock products, hidden catalog products, categories, cart, checkout, my-account, and product search | Frontend plus sitemap and plugin settings on a test shop |
| Product content storage | Where the short description, long description, and gallery alt live, and how a builder-owned product template changes the write path | Test shop with classic content and one builder-owned product template |

Gate: no adapter is marked done until its row is confirmed and the evidence is linked in the adapter file.

## 9. Evals (Phase 5)

- Build a matrix of fixture sites (local WP or wp-env): Rank Math or Yoast, crossed with Elementor, Bricks, Divi or plain Gutenberg, giving roughly 8 to 10 priority combos. Priority themes inside that matrix are Hello Elementor (paired with Elementor), Astra, and Twenty Twenty-Five. At least two priority combos are shops: WooCommerce with Rank Math, and WooCommerce with Yoast, one of them using a builder on the product template. Every other first-class theme gets a detection fixture that proves `wp-detect` names it and applies its schema and breadcrumb rules, without a full stack combo. Every other first-class SEO plugin gets a fixture that proves detection, a read of title, description, canonical, robots, and schema, sitemap ownership, and a dry-run meta write.
- Each fixture has known planted issues (missing meta, duplicate H1, bad canonical, blocked AI crawler, duplicate schema, noindex on a money page). Shop fixtures also plant duplicate Product schema, an indexable cart URL, a product missing meta, an out-of-stock product left in the sitemap, a thin category, and a gallery image missing alt.
- Per-skill rubric: detection correct, issues found, no false fixes, dry-run diff correct, no forbidden write.
- Regression gate: a skill change must not lower any prior combo's score.
- Add LLM-judge evals only after deterministic checks pass.

## 10. Phases and acceptance criteria

| Phase | Deliverable | Done when |
|---|---|---|
| 0 | License audit, skill inventory, verification matrix | Every matrix row confirmed or marked unsupported |
| 1 | Scaffold, `wp-detect`, `AGENTS.md`, Cursor rules | `wp-detect` correctly fingerprints all fixture combos |
| 2 | Plugin, builder, theme, and WooCommerce adapters | Each adapter implements read/write contract and passes its row |
| 3 | Ported SEO, GEO, and ecommerce skills | Each skill runs on at least 2 stack combos. `wp-ecommerce-seo` runs on both shop fixtures |
| 4 | Safety layer | Every write path shows dry-run and rollback note |
| 5 | Evals | Rubrics pass on all priority combos |
| 6 | Packaging and docs | Installs via `npx skills add`, Cursor and Claude Code plugin |

Suggested order of work inside Phase 3: `wp-seo-page` and `wp-meta-optimizer` first (smallest write surface), then audit and schema, then `wp-ecommerce-seo`, then GEO skills, then content refresh and internal links last (largest builder-write surface).

## 11. Licensing and attribution

- Two sources are MIT and one is Apache-2.0. Keep original copyright notices in `ATTRIBUTION.md`.
- For any file derived from an Apache-2.0 source, preserve the license notice and state changes made.
- Choose the pack's own license (MIT recommended) only after confirming compatibility with the Apache-2.0 derived material.
- Do not copy the paid-community promotion or any vendor-specific upsell from upstream READMEs.
- Re-check each upstream's license at Phase 0 time; repos change.

## 12. Risks

| Risk | Mitigation |
|---|---|
| Builder data corruption on write | Text-only edits, dry-run, round-trip validation, backup gate |
| Plugin or builder updates break meta keys | Pin tested versions in README, run evals on each major release |
| Divi 5 vs legacy format differences | Detect format first; support legacy read-only if Divi 5 write is unverified |
| Two SEO plugins or theme SEO active | `wp-detect` blocks writes and reports the conflict |
| An SEO suite outside the first-class set is active | The generic fallback reports it and blocks writes. It does not guess meta keys |
| A skill calls a pro-only field while the free suite is active | Each adapter records the free-versus-paid gap. Inactive add-on fields are skipped |
| A theme outside the first-class set has its own schema or header builder | The generic fallback reports the conflict and stops. It does not guess theme option names |
| Theme updates rename schema or breadcrumb settings | Pin the tested version in each theme file. A failed verification row blocks that theme's write notes |
| Duplicate Product schema from WooCommerce and the SEO plugin | `wp-detect` names the owner and blocks a second Product block. Disabling either module requires an explicit request |
| An SEO edit writes price, stock, SKU, or variations | Commerce fields are read-only. Product text writes use a tighter batch cap and the same dry-run gate |
| Product support differs by suite and by free versus paid add-on | Phase 0 records the actual gap for each first-class suite, including Yoast versus the Yoast WooCommerce SEO add-on. Skills stay inside what the active plugin can store |
| Upstream licenses change or differ from this plan | Phase 0 audit |
| Scope creep into subscriptions, bookings, more themes, more SEO plugins, multisite, or ads | WooCommerce core, the first-class theme set, and the first-class SEO suites are in v1. Extensions, other themes, other suites, multisite, and ads stay on the generic path |

## 13. How to use this plan in Cursor

1. Save this file as `.cursor/plans/wordpress-seo-geo-skills.plan.md` in the new repo, or import it from Cursor's plan view.
2. Start with the `p0-*` todos. Do not begin Phase 2 until the Verification Matrix is filled in.
3. Work one todo at a time, committing after each, so adapters can be reviewed independently.
