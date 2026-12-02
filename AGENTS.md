# AGENTS.md — wp-seo-geo-skills

WordPress-native SEO and GEO (generative engine optimization) skills. This file routes a request to the right skill. Skills live in `skills/<name>/SKILL.md`; shared references live in `references/` (mirrored into `skills/wp-detect/references/`).

## Always

1. **Detect first.** Run `wp-detect` before any other skill unless a fingerprint from this session already exists. Every skill branches on it.
2. **Read-only by default.** Never write unless the user asked for a change and approved a dry-run diff. Follow `references/shared/safety.md`.
3. **One owner per output.** One SEO suite owns titles, canonicals, robots, and schema. One system owns Product schema. Report conflicts; do not silently fix them.
4. **Use the adapters.** Meta keys, hooks, and write paths come from `references/plugins/`, `references/builders/`, and `references/themes/`. Never guess a key.
5. **No secrets in output.** Credentials stay in environment variables.

## Router

| The user wants to... | Skill |
|---|---|
| Know what the site runs (SEO plugin, WooCommerce, builder, theme), or any skill needs the stack | `wp-detect` |
| A full SEO and GEO report, or to work through the site in blitz, guided, review, or strict mode | `wp-full-audit` |
| A full-site technical SEO audit | `wp-seo-audit` |
| Audit or improve one URL or post | `wp-seo-page` |
| Write or fix titles and meta descriptions, including templates | `wp-meta-optimizer` |
| Add, fix, or deduplicate structured data (JSON-LD) | `wp-schema` |
| Find keywords and map them to existing posts, pages, products, and categories | `wp-keyword-research` |
| Update or rewrite decaying content | `wp-content-refresh` |
| Find orphan pages or add internal links | `wp-internal-links` |
| Check sitemaps and robots.txt | `wp-sitemap-robots` |
| Take an SEO baseline or check what changed since one | `wp-seo-drift` |
| Check leftover meta after switching SEO plugins, or plan a migration | `wp-migration-check` |
| Product, category, and catalog SEO on WooCommerce | `wp-ecommerce-seo` |
| A GEO (AI search visibility) audit | `wp-geo-audit` |
| Score passages for AI citation or rewrite them to be quotable | `wp-geo-citability` |
| Allow or block AI crawlers (GPTBot, ClaudeBot, PerplexityBot, Google-Extended, ...) | `wp-ai-crawlers` |
| Create or audit llms.txt | `wp-llmstxt` |
| Track brand mentions and citations in AI answers over time | `wp-geo-measurement` |

A full report ("audit everything", "SEO and GEO", "kick the site into gear") is `wp-full-audit`. It runs the other skills and writes one queue. When the user names a few skills rather than the whole pack, run those and merge with `references/shared/output.md`.

## Access levels

Skills work from a URL alone, from WP-CLI, or from the REST API with an Application Password. See `references/shared/access-levels.md`. Prefer WP-CLI when it works in the session.

## Contributing

Edit `references/` and `scripts/` at the repository root, then run `python3 scripts/sync_references.py`. CI runs it with `--check`. See `CONTRIBUTING.md`.
