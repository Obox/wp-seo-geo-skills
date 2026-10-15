# Output rules

Every skill in the pack writes its report the same way so results can be compared across runs and stacks.

## Report shape

1. **Stack line.** One line from the `wp-detect` fingerprint: SEO suite and version, WooCommerce yes or no, builder, theme (and child theme), access level. Example: `Rank Math 1.0.280 · WooCommerce 11.2.1 · Elementor 4.3.5 · Hello Elementor 3.5.1 (child: hello-child) · access: WP-CLI`.
2. **Summary.** Two to four sentences. Lead with the most important finding.
3. **Findings.** Ordered by impact. Each finding has:
   - a short title,
   - the URL or post ID it applies to,
   - the evidence (the observed value, and where it was read: rendered HTML, stored meta key, sitemap, robots.txt),
   - the owner that should fix it (SEO suite, theme, builder, WooCommerce, content),
   - the fix, phrased for the active stack (field name in the active suite's UI, or the adapter write path).
4. **Conflicts.** Anything `wp-detect` flagged (two suites, theme schema next to suite schema, more than one Product owner, builder SEO output). Reported even if the user asked about something else.
5. **Not checked.** What could not be read at this access level, and why.
6. **Proposed writes** (write-capable skills only). The dry-run diff from `shared/safety.md`. Nothing is applied in the same turn unless the user already approved it.

## Evidence rules

- **Missing data is not zero.** If a value could not be read (no access, blocked fetch, no export supplied), say "not measured" and list it under Not checked. Never score it as 0 or as passing.
- **Rendered and stored are different facts.** When both are available, report both. A stored title that the frontend does not show means a cache, a template override, or a second system is involved; that is a finding.
- **Cite the source of every plugin, builder, or theme claim** by linking the adapter file. Do not restate behavior from memory.
- **Docs-only behavior is labelled.** If the adapter marks a claim as Docs-only, the report says "per vendor docs, not verified on this site".
- **Do not invent meta keys, option names, or hooks.** If the adapter does not list it, it is not used.

## Severity

| Level | Use for |
|---|---|
| Critical | Blocks indexing or ranking of money pages: noindex, wrong canonical, robots block, 5xx, duplicate Product owner causing invalid markup |
| High | Clear ranking or citation loss: missing or duplicate title/H1 on important pages, broken internal links to money pages, sitemap missing a public post type |
| Medium | Quality gaps: weak descriptions, missing alt text, thin archives indexed, schema warnings |
| Low | Polish and nice-to-have |

## Secrets

- Never print Application Passwords, API keys, cookies, database credentials, or `wp-config.php` values. Refer to them as "the configured credential".
- Redact credentials in any command you echo: `curl -u "$WP_USER:$WP_APP_PASSWORD"` stays as variables.
- Do not write credentials into files the pack creates (baselines, reports, fixtures).

## Files the pack writes

Reports and baselines go under `.wp-seo-geo/` in the working directory (git-ignored by default). Name files `<skill>-<host>-<YYYYMMDD-HHMM>.md` or `.json`. Never write into the WordPress install except through an adapter write path.
