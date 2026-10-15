# Bricks adapter

Implements [contract.md](contract.md) and the theme-level parts of `../themes/contract.md`. Bricks is both the theme and the builder. Status: **Docs-only**. Bricks is commercial and was not installed on the probe site; the extractor was tested against fixture data built from the published data model. Writes are dry-run only in v1. Evidence: matrix section 5.

Sources: [Bricks Data Model](https://academy.bricksbuilder.io/developer/schema/), [Element Schema](https://academy.bricksbuilder.io/developer/schema/elements/common/element/), [Heading Schema](https://academy.bricksbuilder.io/developer/schema/elements/heading/), [Page Settings](https://academy.bricksbuilder.io/builder/interface/page-settings/), [`bricks/frontend/disable_seo`](https://academy.bricksbuilder.io/developer/hooks/filters/bricks-frontend-disable_seo/).

## Detect

| Item | Value |
|---|---|
| Theme | Template `bricks`, constant `BRICKS_VERSION` |
| Per post | `_bricks_editor_mode = bricks` |
| Public signature | `brxe-` element classes, `bricks-` body classes |

## Storage

- Content areas in post meta as serialized PHP arrays: `_bricks_page_content_2`, `_bricks_page_header_2`, `_bricks_page_footer_2`. Page settings in `_bricks_page_settings`.
- Each area is a **flat** array of `{id, name, parent, children, settings}`; root elements have `parent: 0`. Component instances carry `cid`.

| Content | Element `name` | Settings |
|---|---|---|
| Heading | `heading` | `text`, `tag` (`h1`–`h6`; the extractor assumes `h3` when unset, per the heading schema default) |
| Text | `text-basic`, `text`, `rich-text` | `text` (HTML for `text`), `tag` |
| Image | `image` | `image.id`, `image.url`, `altText` |
| Accordion | `accordion`, `accordion-nested` | `accordions[].title`, `accordions[].content` |
| Button | `button` | `text`, `link.url` |
| Dynamic data | any | Tags like `{post_title}`, `{acf_field}`, `{woo_product_price}` inside text |

## Read

`builder_content.php extract <id>` reads all three areas and lists dynamic tags under `dynamic`. A dynamic tag is a live value. Do not suggest "fixing" it: `{post_title}` in a heading is correct and prints the title.

Header and footer templates (`bricks_template` posts) apply site-wide. Repeated headings come from there.

## Write

Dry-run only. The script counts matches in the stored content and returns an instruction for the user to make in the Bricks editor. Any future write path must `wp_slash()` the array (same unslash behaviour as Elementor) and must keep element IDs, parents, and children unchanged.

`set_alt` on an attachment still applies, because it is media library data. Bricks prints `altText` when set and falls back to the attachment alt (Docs-only).

## SEO layer (theme-level)

Bricks has its own SEO output. Page Settings > SEO prints a document title, meta description, meta keywords, and meta robots; Bricks also prints Open Graph tags. With an SEO suite active, both must be off: Bricks > Settings "Disable Bricks SEO meta tags" and "Disable Bricks Open Graph meta tags", or the filter `bricks/frontend/disable_seo`. `wp-detect` reads `bricks_global_settings` and raises `builder-seo-output` when they are on.

Schema: Bricks does not emit a site schema graph (Docs-only). Breadcrumbs come from the Bricks breadcrumbs element, which prints visible links only (Docs-only); the SEO suite should own BreadcrumbList.

Snippet placement: a child theme (`bricks-child`) or Bricks > Settings > Custom code. Never the parent theme.

## Never

- Write `_bricks_page_*` meta in v1.
- Treat dynamic tags as missing or broken content.
- Leave Bricks SEO meta on next to an SEO suite without reporting it.
