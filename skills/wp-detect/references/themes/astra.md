# Astra

Implements [contract.md](contract.md). Tested: Astra 4.14.1 (free). Evidence: matrix section 7.

## Detect

Template `astra`, constant `ASTRA_THEME_VERSION`. Child theme commonly `astra-child`. Astra Pro is a plugin (`astra-addon`).

## H1

Single posts and pages: `<h1 class="entry-title">` from the post title. Archives: the archive title. Per-page "Disable Title" in the Astra meta box (post meta `site-post-title` = `disabled`; Docs-only key).

## Schema

Astra prints **microdata** by default: Blog, CreativeWork, Organization, Person, SiteNavigationElement, WPHeader, WPFooter (Confirmed). Next to an SEO suite's JSON-LD this is `theme-schema-duplicate`.

- Off switch: `add_filter( 'astra_schema_enabled', '__return_false' );` (`inc/schema/class-astra-schema.php`, Confirmed) in a child theme or site plugin. Breadcrumb microdata separately: `astra_breadcrumb_schema_enabled`.
- Astra Pro has a Customizer toggle for schema (Docs-only).

## Breadcrumbs

Off by default. Setting `breadcrumb-position` in option `astra-settings` (Confirmed). When on, Astra can use its own trail or the SEO suite's (Customizer > Breadcrumb > Source; Docs-only). Prefer the suite's source so visible breadcrumbs match BreadcrumbList.

## Snippet placement

Hooks (Confirmed in source): `astra_head_top`, `astra_body_top`, `astra_header_before`, `astra_header_after`, `astra_content_before`, `astra_content_top`, `astra_entry_content_before`, `astra_entry_content_after`, `astra_footer_before`, `astra_footer_after`. Astra Pro "Custom Layouts" can also inject code (Docs-only).

## Performance settings

Option `astra-settings` (one array): `load-google-fonts-locally`, `preload-local-fonts` (Confirmed keys). Read with `wp option get astra-settings --format=json`.

## Notes

SureRank (same vendor) is common on Astra sites; see `../plugins/surerank.md` for its Product-schema gap.

## Never

- Edit Astra's parent files to remove microdata.
