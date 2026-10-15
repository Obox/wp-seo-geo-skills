# Elementor adapter

Implements [contract.md](contract.md). Tested: Elementor 4.3.5 (free). Evidence: matrix section 4, `evals/verify/results/builder-edit.txt`.

## Detect

| Item | Value | Status |
|---|---|---|
| Plugin | `elementor/elementor.php`, constant `ELEMENTOR_VERSION` | Confirmed |
| Pro | `elementor-pro`, constant `ELEMENTOR_PRO_VERSION` | Docs-only |
| Per post | `_elementor_edit_mode = builder` plus `_elementor_data` | Confirmed |
| Public signature | `elementor-` classes, `data-elementor-type`, `/wp-content/uploads/elementor/css/post-<id>.css` | Confirmed |

The fingerprint's `builders.usage.elementor` counts posts in builder mode.

## Storage

- Layout JSON in post meta `_elementor_data`, a nested tree of elements: `{id, elType, widgetType, settings, elements[]}`.
- `post_content` holds a plain HTML fallback that Elementor regenerates on save. **Never read it as the page and never edit it.**
- Related meta: `_elementor_page_settings`, `_elementor_version`, `_elementor_template_type`, `_elementor_css`, `_elementor_element_cache`, `_elementor_page_assets`.

| Content | Widget | Setting |
|---|---|---|
| Heading | `heading` | `title` (text), `header_size` (`h1`–`h6`, default `h2`). Visual size is `typography_font_size`; a 60px H3 is still an H3 |
| Body text | `text-editor` | `editor` (HTML) |
| Image | `image` | `image.url`, `image.id`, `image.alt`. With an attachment ID, the rendered alt comes from the attachment |
| FAQ / accordion | `accordion`, `toggle` | `tabs[].tab_title`, `tabs[].tab_content` |
| Nested accordion | `nested-accordion` | `items[].item_title`; answers are child containers |
| Button | `button` | `text`, `link.url` |
| Atomic heading (v4) | `e-heading` | `tag`, `title` as `{"$$type": …, "value": …}` |
| Atomic paragraph (v4) | `e-paragraph` | `paragraph` (typed) |
| Atomic image (v4) | `e-image` | `image.src` (typed) |
| Dynamic values | any | `settings.__dynamic__[<setting>]`; the stored setting is a placeholder |

## Read

`builder_content.php extract <id>` walks the tree in render order. Dynamic fields are listed under `dynamic` and never edited. FAQ blocks found in accordions are candidates for FAQ content, not proof of FAQPage schema: Elementor free emits no FAQ schema (Docs-only; check the rendered JSON-LD).

## Write

Write path (Confirmed): `\Elementor\Plugin::$instance->documents->get( $id, false )->save( array( 'elements' => $tree ) )`, run as a real user (`--user=<admin>`). Without a user, `save()` silently does nothing. The edit rendered immediately in testing; the script also deletes the post's CSS file so it regenerates.

A direct `update_post_meta( $id, '_elementor_data', … )` must be `wp_slash()`ed (an unslashed write corrupted the JSON) and did not render until `wp elementor flush_css`. The script never takes that path.

Allowed edits: `replace_text` in `heading.title`, `text-editor.editor`, `button.text`, `accordion`/`toggle` `tab_title` and `tab_content`; `set_heading_level` on `heading` widgets; `set_alt` on attachments. Pages with atomic widgets are dry-run only.

Rollback: the apply output carries the full previous `_elementor_data`; `builder_content.php rollback` saves it back through the same document API (Confirmed). Elementor's own History > Revisions panel is a second route for the user.

## Theme Builder (Pro)

Headers, footers, single templates, archive templates, and WooCommerce product templates are `elementor_library` posts with display conditions (Docs-only). If a heading or schema issue appears on every page, it is in a template. Report the template, not the page. On Hello Elementor, almost every header and footer is a Theme Builder template.

Products built directly with Elementor (`_elementor_edit_mode = builder` on the product) keep their description in `_elementor_data`, not `post_content`. The WooCommerce adapter checks this flag before a description edit.

## WP-CLI

`wp elementor flush_css` (also clears the element cache), `wp elementor replace_urls <old> <new>`. Treat `replace_urls` as a migration tool, not an SEO edit: it rewrites every stored URL.

## Never

- Edit `post_content` on an Elementor page.
- String-replace inside `_elementor_data`.
- Run `wp search-replace` against `_elementor_data`.
- Change widget types, delete elements, or touch style settings.
