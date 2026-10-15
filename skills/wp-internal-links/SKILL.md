---
name: wp-internal-links
description: >
  Maps the internal link graph of a WordPress site and fixes it safely: orphan posts, pages, products, and categories
  with no links from content, pages only reachable through menus or archives, pages more than three clicks deep, broken
  and redirected internal links, generic anchors ("click here", "read more"), and hub-and-spoke gaps. Suggests links
  from pages that already mention the target's topic, with ready-made edits that add the link through the builder
  that stores the source page (Elementor text widgets, blocks, classic), dry-run first. Use when the user asks to "find
  orphan pages", "add internal links", "fix broken internal links", "improve site structure", or "which pages link to
  this one".
license: Apache-2.0
---

# wp-internal-links

Separates links in the content area (editorial) from links in menus, headers, footers, and sidebars (chrome) and from archive listings, because only editorial links say "this page matters for this topic". Adds links only where the exact phrase already appears in body text.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

Run `wp-detect`. Load `shared/safety.md`, `shared/output.md`, `builders/contract.md` (the `add_link` op), and the adapter for each source page's builder.

## 2. Crawl and graph

```bash
S=../wp-detect/scripts
python3 $S/crawl.py https://example.com --wp "wp --path=/srv/site" --limit 500
python3 $S/link_graph.py .wp-seo-geo/crawl-<host>-<time>.json
python3 $S/link_graph.py SNAPSHOT --target https://example.com/money-page/ --max-suggestions 5   # one page
```

`--wp` matters here: it adds published content missing from the sitemap to the crawl (true orphans are often missing from both), plus object IDs and the builder of each source page.

Output: `findings`, `suggestions` (per weak target: candidate source pages, the phrase found, and an `add_link` edit), and `pages_table` (content, listing, and chrome inbound counts, click depth, sitemap membership).

## 3. Interpret

| Code | Meaning | Action |
|---|---|---|
| `orphan` (high) | No links from content and not reachable by crawling (only the sitemap knows it) | Link from two or three topically related posts; if the page should not exist, that is a decision for the user (noindex or merge, never delete) |
| `orphan` (medium) | Reachable through menus or archives but no editorial links | Add contextual links from related content |
| `unreachable` | Crawling from the home page never reaches it | Add to a hub page, category, or menu, then contextual links |
| `deep` | More than three clicks from the home page | Link from a hub or the home page; check pagination on archives |
| `broken` | Content links to a 4xx URL | Replace the link with the moved URL or remove the link text (`replace_text` on the source); or add a redirect through the suite's redirect module after approval |
| `redirect` | Content links through a redirect (including `?p=123` links) | Point the link at the final URL |
| `anchor-generic` | "Click here", "read more", "this", bare URLs | Rewrite the anchor sentence so the link text names the target topic |

Hub and spoke: for each topic cluster (from `wp-keyword-research` or the site's categories), the hub page should link to every spoke and every spoke back to the hub. `pages_table` shows which links are missing.

WooCommerce: products are usually reached through categories (listing links). Add editorial links from buying guides to product categories and key products, not from product to product in bulk.

## 4. Propose

For each suggestion, show the source page, the sentence containing the phrase, the target URL, and the edit:

```json
{"op": "add_link", "find": "widget care between cleanings", "url": "https://example.com/widget-care/"}
```

Choose at most two or three new links per source page and one link per target per source. Prefer phrases that describe the target. If no page mentions the target's topic, suggest a sentence the user can add.

## 5. Apply (only after approval)

Follow `shared/safety.md`: preflight with backup or staging confirmation, dry-run, approval by row, apply once, read back, rollback. Batch cap: 5 builder-owned source pages per approval (posts in blocks or classic count as posts: 25).

```bash
wp eval-file $S/builder_content.php edit <source_id> json:'[{"op":"add_link","find":"exact phrase","url":"https://example.com/target/"}]'            # dry run of one source
# Approved links: one change per source page, through the runner
cat > .wp-seo-geo/changes.json <<'JSON'
{"changes": [{"script": "builder_content.php", "args": ["edit", "<source_id>", "json:[{\"op\":\"add_link\",\"find\":\"exact phrase\",\"url\":\"https://example.com/target/\"}]"]}]}
JSON
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site"                 # preflight + dry run table
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply \
  --confirm "<the user's backup or staging statement, verbatim>" --user <admin>       # apply once, read back, rollback file
```

The script refuses when the phrase is missing, appears more than once, is already a link, sits in a heading or button, or the URL is on another host. Elementor links go only into Text Editor widgets and accordion or toggle answers. Bricks, Divi, Flatsome, and Elementor atomic widgets are dry-run only: give the user the exact phrase and target to link in the builder.

After applying, re-fetch each source page and confirm the link renders (`page_check.py` or `curl`), and keep the rollback file `safe_write.py` saved under `.wp-seo-geo/`.

## 6. Report

Stack line; counts (pages, orphans, unreachable, deep, broken, redirected); findings worst first, with the source pages for broken links; the suggestion table; after writes, the read-back and rollback location.

## Rules

- Never bulk-insert links across the site or with search-replace.
- Internal links only; external links are out of scope for writes.
- Do not add links inside headings, buttons, navigation, or reusable templates.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/tune/site-structure-optimizer/SKILL.md` (commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0) and nowork-studio/notfair-plugin `broken-link-checker` (MIT, Copyright (c) 2026 Toprank Contributors). Changes: rewritten for WordPress; kept orphan, click-depth, hub-and-spoke, and anchor-text analysis and internal broken-link checks; removed external link checking and scoring; added the editorial, listing, and chrome split, WordPress object mapping, phrase-based suggestions, and guarded `add_link` writes through the builder adapters.
