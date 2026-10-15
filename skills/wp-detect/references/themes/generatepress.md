# GeneratePress

Implements [contract.md](contract.md). Tested: GeneratePress 3.6.1 (free). Evidence: matrix section 7.

## Detect

Template `generatepress`, constant `GENERATE_VERSION`. Child theme commonly `generatepress_child`. GP Premium is a plugin (`gp-premium`).

## H1

`<h1 class="entry-title">` on singular pages; archive title on archives. GP Premium "Disable Elements" can hide the title per page (Docs-only).

## Schema

**Microdata** by default (Confirmed). Off switch: `add_filter( 'generate_schema_type', '__return_false' );` (default `microdata`; `inc/theme-functions.php`, Confirmed) in a child theme or site plugin.

## Breadcrumbs

None. Sites add the SEO suite's breadcrumbs through a hook or GP Premium Elements.

## Snippet placement

Hooks (Confirmed in source): `generate_before_header`, `generate_after_header`, `generate_inside_container`, `generate_before_main_content`, `generate_before_content`, `generate_after_entry_content`, `generate_after_content`, `generate_before_footer`, `generate_after_footer`. GP Premium "Elements" (Hooks, Layouts, Site Header) can own the header and footer; content placed there is not on the page itself (Docs-only).

## Performance settings

Option `generate_settings` (array, merged with defaults): `combine_css` (default true), `dynamic_css_cache` (default true), `font_awesome_essentials`, `icons` (Confirmed keys). Read with `wp option get generate_settings --format=json`; missing keys mean defaults.

## Never

- Remove microdata by editing parent templates.
