# Divi adapter

Implements [contract.md](contract.md) and the theme-level parts of `../themes/contract.md`. Divi is a theme with a built-in builder (also sold as the Divi Builder plugin). Status: **Docs-only, read-only in v1**. Divi is commercial and was not installed on the probe site; the extractor was tested against fixture content in both published formats. Evidence: matrix section 6.

Sources: [Divi 5 block format](https://16wells.github.io/divi-docs/internals/block-format/), [Elegant Themes: Divi 5 and shortcodes](https://www.elegantthemes.com/blog/general-news/divi-5-and-the-move-away-from-shortcodes), [Divi theme options](https://www.elegantthemes.com/documentation/divi/theme-options/).

## Detect

| Item | Value |
|---|---|
| Theme | Template `Divi` (or `Extra`), constants `ET_BUILDER_PRODUCT_VERSION` or `ET_CORE_VERSION` |
| Plugin | `divi-builder` |
| Per post | Divi 4: `[et_pb_*]` shortcodes in `post_content`, or `_et_pb_use_builder = on`. Divi 5: `<!-- wp:divi/* -->` blocks in `post_content` |
| Public signature | `et_pb_` classes, `et-db` body class |

`builder_content.php` reports `divi4`, `divi5`, or `divi-mixed` per post. Divi 5 has a backward-compatibility mode, so one site can hold both.

## Storage

Divi 4 (shortcodes in `post_content`):

| Content | Module | Where |
|---|---|---|
| Heading | `et_pb_heading` | `title` attribute, `title_level` |
| Text | `et_pb_text` | Inner HTML (may contain its own `<h2>`–`<h6>`) |
| Image | `et_pb_image` | `src`, `alt` attributes |
| FAQ-like | `et_pb_accordion_item`, `et_pb_toggle` | `title` attribute, inner HTML |

Divi 5 (block comments with JSON attributes):

| Content | Block | Where |
|---|---|---|
| Heading | `divi/heading` | `title.innerContent.desktop.value`; level under `title.decoration.font.font.desktop.value.headingLevel` |
| Text | `divi/text` | `content.innerContent.desktop.value` (HTML) |

Leaf modules are self-closing. Values are per-breakpoint (`desktop`, `tablet`, `phone`); the extractor reads `desktop`.

## Read

`builder_content.php extract <id>` handles both formats. Headings inside a text module's HTML are reported with `source: inline html`; they count toward the outline even though no heading module exists. For Divi 5, the extractor collects `innerContent` values; treat its output as a guide and confirm against the rendered page.

## Write

Read-only. Divi 5 content written outside the Visual Builder can render but become invisible to the builder, and Divi 4 shortcode attributes have their own escaping. Dry-run returns the match count and an instruction for the user to make in the Divi builder. `set_alt` on attachments still applies (media library data); `et_pb_image` modules with their own `alt` attribute override it.

## SEO layer (theme-level)

Divi Theme Options > SEO has custom titles, meta descriptions, keywords, and canonicals for the homepage, single posts, and index pages. With an SEO suite active these must be off. `wp-detect` reads the `et_divi` option (`divi_seo_*` keys) and raises `builder-seo-output` when they are on.

Schema: Divi emits no site schema graph (Docs-only). Breadcrumbs: none by default.

Divi Theme Builder templates (`et_template`, `et_header_layout`, `et_body_layout`, `et_footer_layout`) hold site-wide headers, footers, and post or product layouts. Repeated headings come from there.

Snippet placement: a child theme, or Divi > Theme Options > Integration (header and body code). Never the parent theme.

## Never

- Write Divi shortcodes or Divi 5 blocks in v1.
- Run `wp search-replace` on Divi content.
- Leave Divi SEO options on next to an SEO suite without reporting it.
