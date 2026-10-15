# Hello Elementor

Implements [contract.md](contract.md). Tested: Hello Elementor 3.5.1. Hello Biz uses this file until a real difference is verified. Evidence: matrix section 7.

## Detect

Template `hello-elementor` (child themes often `hello-theme-child-master` or a custom slug). The fingerprint maps `hello-biz` here too.

## H1

Hello prints the page title as an H1 (`<h1 class="entry-title">`) above the content. Elementor pages usually add their own H1 heading widget, giving **two H1s** (Confirmed). Fixes, in order of preference:

1. Per page: Elementor page settings > "Hide Title".
2. Site-wide: Hello > Settings > "Disable page title" (option `hello_elementor_settings_page_title` = `true`), or filter `hello_elementor_page_title`.
3. Change the Elementor heading widget to H2 (`../builders/elementor.md`, `set_heading_level`).

Headers and footers are almost always Elementor Theme Builder templates (Pro). A logo or site title wrapped in an H1 there appears on every page.

## Schema

None (Confirmed). The SEO suite is the only structured-data source.

## Breadcrumbs

None. Breadcrumbs, if any, are an Elementor widget or the SEO suite's shortcode or block.

## Other SEO output: meta description

**Hello prints its own `<meta name="description">` from the post excerpt on every singular page that has one** (`hello_elementor_add_description_meta_tag`, hooked to `wp_head`). It does not check for an SEO plugin. Products count: the short description is the excerpt. Confirmed with Yoast, Rank Math, and Slim SEO active on a product with a short description: two description tags on the page.

- Off switch: Hello > Settings > "Disable description meta tag" (option `hello_elementor_settings_description_meta_tag` = `true`), or `add_filter( 'hello_elementor_description_meta_tag', '__return_false' );`. Confirmed: with the option on, only the suite's tag remains.
- `wp-detect` raises `theme-seo-output` (high) when the tag is on and a suite is active.

Other Hello settings in the same panel: `hello_elementor_settings_skip_link`, `_header_footer`, `_hello_style`, `_hello_theme` (value `true` disables each).

## Snippet placement

Elementor Custom Code (Pro), a site plugin hooked to `wp_head` / `wp_body_open`, or a child theme. Hello has no theme hooks of its own beyond core ones.

## Performance settings

Hello loads minimal CSS (`hello_elementor_settings_hello_style` / `_hello_theme` switch the theme stylesheets off). Fonts and lazy loading are Elementor's (Elementor > Settings > Performance). Read, do not change.

## Never

- Leave two meta descriptions in place without reporting `theme-seo-output`.
- Report the duplicate H1 as a content bug without naming the Hello title as one of the two.
