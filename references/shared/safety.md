# Safety

Every skill is read-only by default. Writing is a separate step the user asks for, after they have seen a dry-run diff. These rules also live in `.cursor/rules/wp-seo-geo.mdc` so they hold when no skill is loaded.

The write cycle is: **read, propose, approve, apply once, read back**.

## 0. The runner

Every write in this pack goes through `scripts/safe_write.py`, which implements sections 1 to 6 below for the four write scripts (`seo_meta.php set`, `builder_content.php edit|rollback`, `woo_catalog.php set short|catdesc`, `suite_settings.php robots|llms`). A skill builds a change file and hands it to the runner; it does not call a write script with `apply` itself.

```bash
S=../wp-detect/scripts
cat > .wp-seo-geo/changes.json <<'JSON'
{"changes": [
  {"script": "seo_meta.php", "args": ["set", "post", "42", "title=Acme Plumbing %sep% 24/7 Repairs in Leeds"]},
  {"script": "woo_catalog.php", "args": ["set", "short", "105", "b64:<base64 text>"]}
]}
JSON
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "$WP"                     # preflight + dry run, writes nothing
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "$WP" --apply \
  --confirm "<the user's backup or staging statement, verbatim>" [--user <admin login, Elementor only>]
python3 $S/safe_write.py --rollback .wp-seo-geo/rollback-<host>-<time>.json --wp "$WP"   # dry run of the undo; add --apply --confirm to run it
```

What the runner enforces, so the skill does not have to re-check it:

| Check | Behaviour |
|---|---|
| Whitelist | Only the four write scripts above. `apply` or `--` flags inside `args` are refused. |
| Preflight | `scripts/preflight.py`: stack, environment, conflicts, backup plugins. A conflict that blocks the write area (two SEO suites, theme or plugin SEO output, two Product schema owners) stops the run. |
| Dry run | Every change is dry-run with fresh `before` values and printed as one DRY RUN table. Dry run is the default. |
| Caps | Counted across the whole change file: 25 posts or pages, 25 terms, 10 products or product categories, 5 builder-owned items, 1 settings change. Target types are looked up, not guessed. |
| Builders | Divi, Bricks, and Flatsome changes print their diff and block the apply (dry-run only in v1). |
| Confirmation | `--apply` needs `--confirm` naming a backup, snapshot, staging, or local copy. "yes", "go ahead", or "ok" alone is refused. |
| Apply | Changes run in file order, once each. The first error or read-back mismatch stops the run; the rest are reported as not attempted. |
| Read-back | Uses each script's own read-back; robots.txt and llms.txt are re-read with `suite_settings.php get`. |
| Rollback | Written newest-first to `.wp-seo-geo/rollback-<host>-<time>.json` with the confirmation and stack, and printed as a ROLLBACK block. `--rollback FILE` replays it through the same cycle. |

`preflight.py --wp "$WP" --areas seo,content` prints the PREFLIGHT block on its own (exit 2 when a requested area is blocked). Use it at the start of a write conversation, before drafting changes.

## 1. Preflight (before any write)

Print this block and stop until every line is satisfied:

```text
PREFLIGHT
  Site:            <home URL>  (environment: production | staging | local)
  Stack:           <fingerprint stack line>
  Conflicts:       none | <list>        -> any conflict blocks writes
  Backup/staging:  <user's confirmation, verbatim>
  Access level:    wp-cli | rest
  Scope:           <post/term IDs, or "N items" with the list attached>
  Batch cap:       <cap for this target type>
  Fields:          <exact fields to change, e.g. rank_math_description>
```

- **Backup or staging confirmation is required.** Accept "I have a backup from <time/tool>" or "this is staging/local". Do not accept silence or "go ahead" without it. On `local` (a dev copy the user named as local), a stated confirmation is still required but can be one word.
- **Conflicts block writes.** If `wp-detect` reports two SEO suites, an unknown suite (`generic` adapter), or more than one Product schema owner when the write touches schema, stop and report.
- **Scope is explicit.** Never write to "all posts". List IDs. A query that selects IDs is shown and its result count stated before writing.

## 2. Dry-run diff

Show every change before applying it:

```text
DRY RUN  (nothing has been written)
  #  target            field                     before                      after
  1  post 42 (page)    rank_math_title           "Home - Acme"               "Acme Plumbing | 24/7 Repairs in Leeds"
  2  post 42 (page)    rank_math_description     (empty)                     "Licensed plumbers ..."
  3  term 17 (product_cat) description           "<p>Widgets</p>"            "<p>Hand-made widgets ...</p>"
```

- `before` is read at dry-run time from the store the adapter names, not from memory.
- Long values (descriptions, builder text) show a unified diff instead of full before/after.
- Builder edits show the element path (for example `elementor:3f2a1b > heading > settings.title`) and the parsed text, never raw JSON blobs.
- The user approves the whole diff or a subset by row number. Anything not approved is not written.

## 3. Apply once

- Use the adapter's write path only (for example AIOSEO's model, SureRank's API, Elementor's Document save). Never a raw SQL UPDATE unless the adapter names it as the path.
- Write each approved row once. **Stop on the first error**; report what was written and what was not.
- Do not retry a failed write with a different method in the same turn.
- Clear the caches the adapter names (Elementor CSS, Rank Math sitemap files, TSF transients, Yoast term indexable rebuild) after the batch.

## 4. Read back

After writing, re-read every changed field from the store and, when possible, from the rendered page. Report each row as `verified`, `stored but not rendered` (cache or override, investigate), or `failed`.

## 5. Rollback note

Every write ends with a rollback note the user can run or hand to a developer:

```text
ROLLBACK  (written <ISO timestamp>, <N> changes)
  wp post meta update 42 rank_math_title 'Home - Acme'
  wp post meta delete 42 rank_math_description          # was empty
  wp term update product_cat 17 --description='<p>Widgets</p>'
  Saved to .wp-seo-geo/rollback-<host>-<YYYYMMDD-HHMMSS>.json
```

Use the adapter's rollback form (for grouped or array meta, restore the full previous array; for builder data, restore the saved revision or the backed-up meta value). Write the same data as JSON under `.wp-seo-geo/`.

## 6. Batch caps

| Target | Max items per approved batch |
|---|---|
| Posts and pages (SEO fields) | 25 |
| Terms (SEO fields, descriptions) | 25 |
| Products and product categories (SEO fields, descriptions, alt text) | 10 |
| Builder-owned content (any builder) | 5 |
| robots.txt, sitemap settings, suite options | 1 change set, always shown in full |

A larger job is split into batches; each batch has its own dry-run, approval, and read-back.

## 7. Never

- Delete posts, terms, media, meta keys, options, or tables. Clearing a field is written as setting it to empty, and only when the user asked for it.
- Run search-replace across builder meta (`_elementor_data`, `_bricks_page_*`, Divi content) or across the database.
- Edit parent theme files, plugin files, `wp-config.php`, or `.htaccess`. Code snippets go in a child theme, a must-use plugin the user creates, or a documented hook in the user's own snippet manager.
- Write WooCommerce price, regular or sale price, stock, SKU, global unique ID (GTIN/MPN/ISBN), attributes, variations, orders, or customer data. These are read-only context.
- Turn off WooCommerce structured data, an SEO suite module, or a theme feature unless the user explicitly asked for that specific change.
- Write to a field the active plan does not have (a pro-only field on a free install).
- Write Divi (4 or 5) content, Flatsome UX Builder content, or Bricks content. These are dry-run only in v1 until verified on a test site (see `../verification-matrix.md` sections 5 to 7). The skill still produces the diff so a human can apply it in the builder.
- Print or store credentials (see `output.md`).
- Create, overwrite, or delete a physical `robots.txt`, `llms.txt`, or sitemap file. robots.txt rules go through the SEO suite's editor (`suite_settings.php robots`); llms.txt through the suite's generator (`suite_settings.php llms`) or a file the user publishes themselves from the draft. A physical file that shadows the suite's output is reported, not removed.
- Add statistics, quotes, customer counts, test results, certifications, or sources that are not already on the site or supplied by the user. GEO and content rewrites restructure what exists; a missing fact is listed as "needs a source from you".
