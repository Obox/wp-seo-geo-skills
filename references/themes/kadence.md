# Kadence

Implements [contract.md](contract.md). Tested: Kadence 1.5.2 (free). Evidence: matrix section 7.

## Detect

Template `kadence`, constant `KADENCE_VERSION`. Child theme commonly `kadence-child`. Kadence Pro is a plugin.

## H1

Singular pages print the title H1 in the "title area" above or inside the content (Customizer per post type). Archives print the archive title.

## Schema

**Microdata** by default: Blog, WPHeader (Confirmed). Off switch: theme option `microdata`, defined in the Customizer's General > Performance options (`inc/customizer/options/general-performance-options.php`, Confirmed), or filter `kadence_microdata` (Confirmed). `wp-detect` reads both through `\Kadence\kadence()->option( 'microdata' )`.

## Breadcrumbs

Option `breadcrumb_engine`: empty means Kadence's own trail; `rankmath`, `yoast`, or `seopress` hands breadcrumbs to that suite (Confirmed). Recommend matching the active suite so visible breadcrumbs match BreadcrumbList. Other suites (AIOSEO, SiteSEO, SureRank, TSF, Slim SEO) are not in Kadence's list; leave the engine on Kadence and check for a duplicate BreadcrumbList.

## Snippet placement

Hooks (Confirmed in source): `kadence_before_wrapper`, `kadence_before_header`, `kadence_after_header`, `kadence_before_content`, `kadence_before_main_content`, `kadence_single_before_entry_content`, `kadence_single_after_entry_content`, `kadence_after_main_content`, `kadence_before_footer`, `kadence_after_footer`. Kadence Pro "Hooked Elements" (Docs-only).

## Performance settings

Theme mods (or a Kadence option array when the site uses option storage): `load_fonts_local`, `preload_fonts_local`, `enable_preload` (Confirmed keys, read through `\Kadence\kadence()->option()`). Read with `wp eval 'echo wp_json_encode( array( \Kadence\kadence()->option( "load_fonts_local" ), \Kadence\kadence()->option( "enable_preload" ) ) );'`.

## Never

- Call `kadence()` without its namespace in WP-CLI; it is `\Kadence\kadence()`.
