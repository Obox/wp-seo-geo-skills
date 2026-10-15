# Builder adapter contract

Content on a WordPress page lives in one of several formats. Every skill that reads headings, body text, FAQs, images, or links, or proposes a text edit, goes through this contract instead of reading `post_content` directly. Elementor stores the real page in post meta and leaves only a regenerated fallback in `post_content`; reading or editing that fallback is the most common way to get a page wrong.

Adapters: [Elementor](elementor.md), [Bricks](bricks.md), [Divi](divi.md), [Core editor](core.md) (blocks and classic). Flatsome UX Builder content is covered in `../themes/flatsome.md`.

## Operations

| Operation | Returns | How |
|---|---|---|
| `extract_structure(post)` | Format, ordered headings (level, text), text blocks with word counts, images with alt and attachment ID, links (internal or external), FAQ-like blocks, dynamic fields, `writable` with the reason when false | `wp eval-file scripts/builder_content.php extract <id>` |
| `apply_text_edits(post, edits)` | Dry-run table (path, before, after); after approval, applied rows, read-back, rollback data | `wp eval-file scripts/builder_content.php edit <id> <edits> [apply] --user=<admin>` |
| rollback | Restores the exact content captured before an apply | `wp eval-file scripts/builder_content.php rollback <id> <rollback file or b64:…> apply --user=<admin>` |

In an installed pack the script is `../wp-detect/scripts/builder_content.php`. URL-only access: use `scripts/fetch.py URL --json` (`headings`, `text_blocks`, `images`, `links`, `jsonld`). It sees the rendered page, including theme and template output, and cannot write.

Stored structure and rendered page differ. The theme usually prints the post title as an H1 outside the builder content, and builder templates (headers, footers, product layouts) add more. Heading audits combine both: stored structure tells you **where to fix**, the rendered page tells you **what search engines see**.

## Edits

Edits are a JSON array, passed as a file on the WordPress host, `b64:<base64>` (works over `--ssh`), or `json:<inline>`.

| Op | Fields | Effect |
|---|---|---|
| `replace_text` | `find`, `replace` | Replace visible text. `find` must match exactly once across all text-bearing fields and may not contain `<`, `>`, `[`, or `]`. Text inside tags, attributes, block comments, and shortcodes is never touched |
| `set_heading_level` | `find` (exact heading text), `level` (`h1`–`h6`) | Change the semantic level of one heading. Visual size is a separate style setting and is left alone |
| `set_alt` | `attachment_id`, `alt` | Set the media library alt (`_wp_attachment_image_alt`). Works on every format, because it is attachment data, not builder data |
| `set_inline_alt` | `src` (a unique part of the image URL), `alt` | Blocks and classic only: set the `alt` on the one `<img>` in `post_content` whose `src` contains that text. Needed because block images keep the alt they were inserted with |
| `add_link` | `find` (exact visible phrase), `url` (same host as the site) | Wrap the one occurrence of `find` in `<a href="url">`. Matches only body text outside existing links, headings, and buttons. Elementor: Text Editor widgets and accordion or toggle answers only. Blocks and classic: `post_content`. Refused when the phrase is missing, appears more than once, is already linked, or the URL is on another host |

Anything else (adding or removing elements, external links, schema blocks, styles, layout) is out of scope for v1. Propose it as a manual step for the user to make in the builder.

## Format and write support

| Format | Detected by | Read | Write |
|---|---|---|---|
| `elementor` | `_elementor_edit_mode = builder` and `_elementor_data` | Confirmed | Yes, through `Document::save()` (Confirmed) |
| `elementor` with atomic (v4) widgets | `e-heading`, `e-paragraph`, `e-image` element types | Confirmed in source | Dry-run only |
| `blocks` | `has_blocks( post_content )` | Confirmed | Yes, `wp_update_post` (Confirmed) |
| `classic` | No blocks, no builder | Confirmed | Yes, `wp_update_post` (Confirmed) |
| `bricks` | `_bricks_editor_mode = bricks` | Docs-only format | Dry-run only |
| `divi4` | `[et_pb_` shortcodes or `_et_pb_use_builder = on` | Docs-only format | Dry-run only |
| `divi5` | `<!-- wp:divi/` blocks | Docs-only format | Dry-run only |
| `divi-mixed` | Both | Docs-only | Dry-run only |
| `flatsome` | UX Builder shortcodes with the Flatsome theme | Docs-only | Dry-run only |

Dry-run on a read-only format still counts matches, so the user gets an exact instruction ("change 'X' to 'Y' in the heading element") to carry out in the builder.

## Safety rules the script enforces

- Every `find` matches exactly once or the whole batch is refused.
- Elementor: the edited tree must round-trip as JSON and keep every existing key; the only key an edit may add is `settings.header_size`. Dynamic fields (`__dynamic__`) are skipped.
- Blocks: the block count must not change.
- Stops before writing if any edit fails. One post per call; the batch cap for builder content is 5 posts per approval (`../shared/safety.md`).
- Output includes `rollback_data`. Save it to `.wp-seo-geo/rollback-<host>-<post>-<time>.json` before reporting the write.

## FAQ and schema blocks

`extract` lists FAQ-like content under `faq`: Elementor accordions and toggles, Bricks accordions, Divi accordion and toggle modules, core Details blocks, and the Yoast and Rank Math FAQ blocks. Only the suite FAQ blocks emit FAQPage schema by themselves. For the rest, `wp-schema` may propose FAQPage through the SEO suite's schema filter (`../plugins/<adapter>.md`, Schema section), built from the extracted questions and answers, so the markup always matches visible text. Builders do not get a second JSON-LD block injected into their content.

## Builder-owned templates

Elementor Pro Theme Builder, Bricks templates, and Divi Theme Builder put headers, footers, archive layouts, and product layouts in separate template posts. A heading that appears on every page usually lives there, not on the page. `extract` on the page will not show it; the rendered page will. Name the template as the place to fix it and stop. Template edits are out of scope for v1 (Docs-only).

## Evidence

Matrix sections 4 (Elementor), 5 (Bricks), 6 (Divi), 13 (product content). Round trip: `evals/verify/results/builder-edit.txt` (`evals/verify/builder-edit-test.sh`, fixtures from `evals/verify/builder-fixtures.php`). `add_link` on blocks and Elementor, with refusals and rollback: `evals/verify/results/add-link.txt` (`evals/verify/add-link-test.sh`).
