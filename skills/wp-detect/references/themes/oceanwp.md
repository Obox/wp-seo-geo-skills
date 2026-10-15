# OceanWP

Implements [contract.md](contract.md). Tested: OceanWP 4.2.7 (free). Evidence: matrix section 7.

## Detect

Template `oceanwp`, constant `OCEANWP_THEME_VERSION`. Child theme commonly `oceanwp-child-theme-master`. Ocean Extra is a companion plugin.

## H1

**Single posts print "Blog" as the H1** from the page header, and the post title is not an H1 (Confirmed). Theme mod `ocean_blog_single_page_header_title` (default `blog`); setting it to `post-title` makes the post title the H1. `wp-detect` adds a note when it is not `post-title`. Audits must report this as a theme setting, not a content bug.

Pages and archives print their own title in the page header.

## Schema

**Microdata** by default, including Article, BreadcrumbList, Brand, WPSideBar (Confirmed). Off switch: theme mod `ocean_schema_markup` (default true), filter `ocean_schema_markup` (`inc/helpers.php`, Confirmed).

## Breadcrumbs

Visible by default with BreadcrumbList microdata (`oceanwp_breadcrumb_trail`, `oceanwp_breadcrumb_trail_args`). Theme mod `ocean_breadcrumbs`. With an SEO suite that also prints BreadcrumbList, there are two; turning off `ocean_schema_markup` removes the theme's microdata copy.

## Snippet placement

Hooks (Confirmed in source): `ocean_before_outer_wrap`, `ocean_before_header`, `ocean_after_header`, `ocean_before_main`, `ocean_before_content`, `ocean_after_content`, `ocean_after_main`, `ocean_before_footer`, `ocean_after_footer`, `ocean_after_outer_wrap`.

## Performance settings

Theme mods: `ocean_enable_google_fonts`, `ocean_local_google_font`, legacy `ocean_disable_google_font`, plus `ocean_performance_*` toggles for emoji, Font Awesome, Simple Line Icons, lightbox, and widget styles (Confirmed names). Read with `wp theme mod get <key>`.

## Never

- Report "missing H1" on OceanWP single posts without checking `ocean_blog_single_page_header_title`.
