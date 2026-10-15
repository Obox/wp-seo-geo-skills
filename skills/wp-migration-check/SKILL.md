---
name: wp-migration-check
description: >
  Checks a WordPress site before or after switching SEO plugins (Yoast SEO, Rank Math, AIOSEO, SiteSEO, SureRank,
  SEOPress, The SEO Framework, Slim SEO) or after running an importer. Reads every suite's stored titles, descriptions,
  canonicals, robots settings, focus keywords, and Open Graph values whether or not the plugin is still active,
  compares them with the active suite for posts, pages, products, and terms, and reports values that were not carried
  over, noindex settings that were lost, titles with the old suite's variables (%%title%% under Rank Math), redirect
  stores, and two suites active at once. Read-only. Use when the user asks "I switched from Yoast to Rank Math, did
  everything migrate", "plan an SEO plugin migration", "leftover SEO plugin data", or "my titles show %%sitename%%".
license: MIT
---

# wp-migration-check

Leftover meta from a previous SEO suite is harmless to rendering (inactive plugins print nothing) and is the rollback path, so it is never deleted. What matters is whether the active suite holds the values that should have moved, and whether anything moved in the wrong syntax.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

1. Run `wp-detect`. Two active suites (`multiple-seo-suites`) means both print head tags; `compare` refuses until one is chosen.
2. Load `shared/safety.md`, `shared/output.md`, `references/migration-map.md`, and the active suite's adapter.
3. WP-CLI access is required; stored values from inactive plugins are not visible from the front end or REST.

## 2. Before a switch (planning)

```bash
S=../wp-detect/scripts
wp eval-file $S/migration_check.php summary                   # which suites hold data, settings options, redirect stores
python3 $S/drift.py baseline https://example.com --wp "wp --path=/srv/site" --limit 300
```

Plan from `migration-map.md`: what the target suite's importer moves, what it does not (schema settings, redirects in some pairs, site templates), and which free-plan fields do not exist in the target (adapter **Free versus paid**). Recommend staging first, the importer second, then this check.

## 3. After a switch (verification)

```bash
wp eval-file $S/migration_check.php summary
wp eval-file $S/migration_check.php compare 500 all            # limit, post | term | all
python3 $S/drift.py check .wp-seo-geo/baseline-<host>-<time>.json --wp "wp --path=/srv/site"
```

`compare` output: `active`, `sources`, `counts` (objects, carried, missing, differs, robots_lost, untranslated_variables), and `findings` with kind, ID, type, label, URL, field, source suite, source value, active value.

| Code | Severity | Meaning | Action |
|---|---|---|---|
| `noindex-not-carried` | high | The page was noindex under the old suite and is indexable now (or the reverse) | Confirm intent; a lost noindex exposes thin, private, or thank-you pages |
| `untranslated-variable` | high | The active suite stores a value in another suite's variable syntax; it prints literally | Translate with the variable table in `migration-map.md` |
| `not-migrated` | medium (title, description, canonical), low (others) | Old value exists, active field is empty, so the template prints instead | Copy if the old value was better than the template; translate variables first (`variables` lists them) |
| `value-differs` | review | Both suites hold values | Usually edited after the switch; no action unless the old one was better |
| `nofollow-not-carried` | medium | Same as noindex | Confirm intent |

The drift check adds what `compare` cannot see: template-driven titles that changed, schema types that disappeared (Product after leaving Rank Math), sitemap URL changes, and robots.txt changes.

Redirects: `summary.redirect_stores` lists Yoast Premium, Rank Math, AIOSEO Pro, SureRank, the Redirection plugin, and SEOPress Pro stores with row counts. A count that dropped to zero after a switch means redirects were not imported. This pack does not write redirects.

## 4. Fix (only when asked)

Copy values one object at a time with the active suite's write path, after the user approves a dry-run (`shared/safety.md`; cap 25 posts or terms, 10 products or product categories per batch):

```bash
cat > .wp-seo-geo/changes.json <<'JSON'
{"changes": [{"script": "seo_meta.php", "args": ["set", "post", "81", "title=Widget Cleaning Guide | Probe", "description=..."]}]}
JSON
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site"                 # preflight + dry run table
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply \
  --confirm "<the user's backup or staging statement, verbatim>"       # apply once, read back, rollback file
```

Re-run `compare` and report the counts before and after.

## 5. Report

1. Stack line; active suite; suites with leftover data and their counts.
2. Summary: lost noindex and untranslated variables first, then the number of objects whose old values were not carried.
3. Findings table grouped by code, with source and active values side by side.
4. Drift findings caused by the switch (template output, schema, sitemap, robots.txt).
5. Redirect store counts.
6. Not checked: AIOSEO terms on free (no per-term storage), fields the target suite does not have.

## Rules

- Never delete old suite meta, options, or tables, and never deactivate or uninstall a plugin for the user.
- Never use `wp search-replace` to rename meta keys between suites.
- Never copy values while two suites are active.
- Site templates, schema settings, and redirects are re-created in the new suite's settings by the user and verified by rendered output; they are not copied by key.

## License

MIT. Original to this pack.
