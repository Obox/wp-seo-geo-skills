---
name: wp-geo-citability
description: >
  Scores the passages of WordPress posts, pages, and WooCommerce products for how quotable they are by AI answer
  engines (answer-first, self-contained, structured, specific data, first-hand detail; 134-167 word sweet spot), on the
  rendered builder output, and rewrites the weakest passages through the builder that stores them (Elementor, blocks,
  classic; Bricks and Divi as hand-over). Product pages are scored separately for the short description, the long
  description, FAQ, comparison, and specification passages. Never invents statistics, quotes, or sources. Use when the
  user asks to "make this page citable by ChatGPT", "optimize content for AI Overviews", "GEO rewrite", "answer-first
  content", or "why is our page not quoted by Perplexity".
license: Apache-2.0
---

# wp-geo-citability

AI answer engines lift passages, not pages. A passage gets quoted when it answers a question on its own, names its subject, and carries a fact worth citing. This skill finds the passages that fall short and fixes them in place.

Reference files named below (`shared/`, `plugins/`, `builders/`, `themes/`, `schema-templates/`, `migration-map.md`, `wp-cli-recipes.md`, `rest-api-recipes.md`, `verification-matrix.md`) live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`, resolved from this skill's folder). Python 3 standard library only. On a remote site, pipe PHP scripts: `wp --ssh=user@host/path eval-file - <args> < $S/<script>.php` (`wp-cli-recipes.md`).

## 1. Detect and load

Run `wp-detect`. Load `shared/safety.md`, `shared/output.md`, `builders/contract.md` (`replace_text`), the adapter for the page's builder, and `plugins/woocommerce.md` on shops.

## 2. Score

```bash
S=../wp-detect/scripts
python3 $S/citability.py https://example.com/guide/ --wp "wp --path=/srv/site"        # every passage, with edit paths
python3 $S/citability.py URL1 URL2 URL3 --all                                          # several pages, all passages listed
python3 $S/citability.py --text draft.md                                               # a draft before it is published
```

The parser keeps the content area and drops header, footer, navigation, sidebars, cookie banners, and related-product grids. Sections split at H2 to H4 and at product zones (short description, description tab, additional information table). With `--wp` each passage gets an `edit_path`: the Elementor widget (`/container/widget:editor`), `post_content`, `woo_catalog.php set short` for the short description, or "not in stored content" (theme, template, widget, or plugin output that this skill must not edit).

Per passage: `words`, `score` (0-100), `grade`, `breakdown`, `weakest`, `advice`, `kind` (`passage`, `faq`, `comparison`, `specs`, `short_description`, `description`). Per page: `average`, `coverage_65` (share of passages at 65+), `optimal_length` (count in 134-167 words), `by_kind`. Labelled Estimated.

| Dimension | Weight | Rewards |
|---|---|---|
| Answer-first | 30 | A definition or direct claim in the first sentences ("X is", "X takes", numbers early); a question heading; short sentences |
| Self-contained | 25 | 134-167 words; few pronouns pointing outside the passage; named people, products, places |
| Structure | 20 | 10-20 word sentences; lists or tables; ordinal steps; a descriptive heading |
| Specific data | 15 | Percentages, prices, measurements, durations, years, a named source ("according to ...") |
| Original | 10 | First-hand evidence ("we tested", "in our workshop", "across 40 units"), examples, named tools |

## 3. Interpret

| Code | Meaning | Action |
|---|---|---|
| `citability-low` | Page average under 35 | Rewrite the top three weakest passages first; check the page answers one clear question |
| `passage-weak` | A passage under 35 | Rewrite per its `advice` |
| `no-passages` | No section of 20+ words in the served HTML | Content rendered by JavaScript, tabs loaded on click, or a thin page. Route to `wp-seo-page` / the builder settings |
| `product-no-specs` | No attribute table or specification list | Ask the merchant for attributes. Attributes are commerce data: read-only here; they add them in WooCommerce |
| `product-no-faq` | No question-headed section on a product | Add an FAQ section to the long description (builder-aware) |
| `short-description-thin` | Short description under 20 words | `woo_catalog.php set short` (cap 10 products) |

Query fan-out: answer engines split a question into sub-queries ("cost", "how long", "vs", "for beginners"). List the sub-questions the page's topic implies, map each to a passage, and propose a question-headed section for each gap. `wp-geo-measurement` (`geo_panel.py init --fanout`) checks which sub-questions the site is actually cited for.

## 4. Rewrite

For each weak passage, draft a replacement that:

- opens with a one or two sentence direct answer naming the subject;
- stays near 134-167 words and replaces "it/this/they" with the noun;
- uses only facts already on the page, in the site's other content, or supplied by the user. When a number, source, or test result would help and none exists, write `[needs: the measured battery life]` and ask; never invent statistics, quotes, studies, or customer names;
- keeps the site's voice, product names, and claims (no new superlatives, prices, or guarantees);
- for platform nuance: Google AI Overviews and AI Mode draw from pages Google already ranks (classic SEO still matters); Perplexity and ChatGPT search favour recent, well-sourced, clearly structured passages; FAQ and comparison sections serve all of them.

Show before and after with the new score (`citability.py --text`).

## 5. Apply (only after approval)

`shared/safety.md`: backup or staging confirmation, dry run, apply once, read back, rollback. Caps: 25 posts, 10 products, 5 builder-owned pages per approval.

```bash
wp eval-file $S/builder_content.php edit <id> json:'[{"op":"replace_text","find":"<exact current sentence or paragraph>","replace":"<approved text>"}]'          # dry run
# Approved rewrites (builder text and product short descriptions) through the runner
cat > .wp-seo-geo/changes.json <<'JSON'
{"changes": [
  {"script": "builder_content.php", "args": ["edit", "<id>", "b64:<base64 of the edits JSON>"]},
  {"script": "woo_catalog.php", "args": ["set", "short", "<product_id>", "b64:<base64 text>"]}
]}
JSON
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site"                 # preflight + dry run table
python3 $S/safe_write.py .wp-seo-geo/changes.json --wp "wp --path=/srv/site" --apply \
  --confirm "<the user's backup or staging statement, verbatim>" --user <admin>       # apply once, read back, rollback file
```

`replace_text` matches visible text in one field, exactly once, without tags; split a paragraph containing links into the text around them. Bricks, Divi, and Flatsome are dry-run only: hand over the exact before and after. Passages marked "not in stored content" go to the user with their source (theme, template, widget). Re-run `citability.py` on the live URL and record the score change.

## Rules

- No fabricated data, quotes, sources, reviews, or first-hand claims.
- Never change prices, stock, SKUs, GTINs, attributes, or variations.
- Do not keyword-stuff or add hidden text for crawlers; what users see is what gets cited.

## License and attribution

Apache-2.0. Derived from aaron-he-zhu/aaron-marketing-skills `seo-geo/implement/geo-content-optimizer` (commit `d86ad03`, Copyright 2024 Aaron He Zhu, Apache-2.0), zubair-trabzada/geo-seo-claude `geo-citability`, `geo-content`, and `geo-platform-optimizer` (MIT, Copyright (c) 2026 Zubair Trabzada), and nowork-studio/notfair-plugin `geo-optimizer` (MIT, Copyright (c) 2026 Toprank Contributors). Changes: rewritten for WordPress; kept the five passage dimensions, their weights, the 134-167 word window, and the citation-readiness rewrite techniques; added builder-aware extraction with per-passage edit paths, WooCommerce product zones scored separately, a draft mode, query fan-out mapping, guarded writes through the builder and WooCommerce adapters, and a strict no-fabrication rule.
