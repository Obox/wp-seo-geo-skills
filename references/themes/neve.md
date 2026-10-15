# Neve

Implements [contract.md](contract.md). Tested: Neve 4.2.16 (free). Evidence: matrix section 7.

## Detect

Template `neve`, constant `NEVE_VERSION`. Child theme commonly `neve-child`. Neve Pro is a plugin.

## H1

Singular title H1; archive title on archives.

## Schema

None (Confirmed). The SEO suite is the only structured-data source.

## Breadcrumbs

Neve renders the SEO suite's breadcrumbs when available (`yoast_breadcrumb` or `rank_math_the_breadcrumbs`; `inc/views/breadcrumbs.php`, Confirmed). No theme trail of its own.

## Snippet placement

Hooks (Confirmed in source): `neve_html_start_before`, `neve_body_start_after`, `neve_before_header_hook`, `neve_after_header_hook`, `neve_before_content`, `neve_before_primary`, `neve_before_post_content`, `neve_after_post_content`, `neve_after_primary`, `neve_after_content`, `neve_before_footer_hook`, `neve_after_footer_hook`. Neve Pro "Custom Layouts" (Docs-only).

## Performance settings

Local Google Fonts: option `nv_pro_enable_local_fonts` (filter `neve_load_remote_fonts_locally`; Confirmed). Read with `wp option get nv_pro_enable_local_fonts`.

## Never

- Recommend turning off theme schema; there is none.
