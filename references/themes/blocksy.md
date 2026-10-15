# Blocksy

Implements [contract.md](contract.md). Tested: Blocksy 2.1.59 (free). Evidence: matrix section 7.

## Detect

Template `blocksy`. Child theme commonly `blocksy-child`. Blocksy Companion is a plugin (free and Pro).

## H1

Singular title H1 in the hero section (Customizer per post type). Category archive H1 reads `Category X` (no colon; Confirmed).

## Schema

**Microdata** by default (Confirmed). Off switch: theme mod `enable_schema_org_markup` (default `yes`; `inc/schema-org.php`, Confirmed), set in the Customizer's General > Engagement options (`inc/options/engagement/general.php`). Read with `blocksy_get_theme_mod()`.

## Breadcrumbs

Theme mod `breadcrumbs_source`: `default` is Blocksy's trail; other values hand it to the active SEO suite (Confirmed key). Prefer the suite.

## Snippet placement

Hooks (Confirmed in source): `blocksy:head:start`, `blocksy:header:before`, `blocksy:header:after`, `blocksy:content:before`, `blocksy:content:top`, `blocksy:single:content:top`, `blocksy:single:content:bottom`, `blocksy:content:bottom`, `blocksy:content:after`, `blocksy:footer:before`, `blocksy:footer:after`. Blocksy Pro "Content Blocks" can inject code (Docs-only).

## Performance settings

Theme mods: `has_lazy_load` (default `yes`; Blocksy's own lazy loading), `has_passepartout`, and font settings (Confirmed keys). Read with `wp eval 'echo blocksy_get_theme_mod( "has_lazy_load", "yes" );'`.

## Never

- Read Blocksy theme mods with plain `get_theme_mod()` and trust the default; use `blocksy_get_theme_mod()`.
