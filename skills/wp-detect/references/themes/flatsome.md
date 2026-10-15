# Flatsome

Implements [contract.md](contract.md). Status: **Docs-only**. Flatsome is commercial (ThemeForest) and was not installed on the probe site. Evidence: matrix section 7.

Sources: [Respira Flatsome notes](https://www.respira.press/docs/builders/flatsome), Flatsome documentation.

## Detect

Template `flatsome`, child theme commonly `flatsome-child`. Public signature: `flatsome` body classes, `/wp-content/themes/flatsome/` assets.

## Content

Flatsome's UX Builder stores layouts as shortcodes in `post_content` (`[section]`, `[row]`, `[col]`, `[ux_text]`, `[title text="…" tag_name="h2"]`, `[ux_image]`). Reusable "UX Blocks" are a separate post type embedded with `[block id="…"]`. Shop, product, and category layouts are often UX Blocks or theme options, not the product's own content.

`builder_content.php` reports format `flatsome` (shortcodes present and the parent theme is Flatsome) and extracts `[title]` headings plus the visible text. **Read-only in v1**: dry-run returns the instruction for the user to make in UX Builder. Product short and long descriptions written in the classic editor (no UX Builder shortcodes) follow `../plugins/woocommerce.md` normally.

## H1

Product pages print the product title as H1. Pages built in UX Builder may add `[title tag_name="h1"]`, giving two H1s; check the rendered page.

## Schema

Unknown in v1. Inspect the rendered page: Flatsome may print microdata on product pages next to WooCommerce's JSON-LD. Report what is there; do not assume an off switch.

## Breadcrumbs

Flatsome prints WooCommerce breadcrumbs on shop pages and can use the SEO suite's breadcrumbs (Theme Options; Docs-only). Check for two BreadcrumbList sources.

## Snippet placement

Flatsome > Advanced > Global Settings has header and footer script fields (Docs-only), or a child theme.

## Performance settings

Flatsome > Advanced > Performance (lazy loading, Google Fonts) (Docs-only). Read only.

## Never

- Write UX Builder shortcodes or UX Blocks in v1.
- Claim Flatsome's schema behaviour without a rendered-page check.
