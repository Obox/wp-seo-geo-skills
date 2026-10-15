# Generic theme fallback

Used for every theme without its own file: Avada, WoodMart, Storefront, classic bundled themes (Twenty Twenty-One and older), custom themes, and unknown children of unsupported parents. Implements the read half of [contract.md](contract.md) from rendered output.

## Detect

The fingerprint records `theme.stylesheet`, `theme.template`, `theme.name`, `theme.version`, `theme.child`, and `theme.block_theme`, with `adapter: generic`. From a URL, the theme comes from `wp-theme-<slug>` / `wp-child-theme-<slug>` body classes and the stylesheet header.

## What to check on the rendered page

| Check | How | Report |
|---|---|---|
| H1 | `fetch.py URL --json` → `h1` | Count and text; name the template as the likely source if it is the same on every page |
| Microdata | `microdata` types | `theme-schema-duplicate` when an SEO suite also prints JSON-LD |
| JSON-LD | `jsonld` emitters | Any unmarked block that is not WooCommerce's Product block may be the theme's |
| Meta description | `description` list | Two entries means a second source; `theme-seo-output` if it is the theme |
| Breadcrumbs | BreadcrumbList in microdata or JSON-LD | Two BreadcrumbLists means theme and suite both print one |

Many commercial themes (Avada, WoodMart, The7, Enfold) have their own SEO, schema, or Open Graph options. Name the overlap from rendered output and point the user to the theme's settings. Do not guess option names.

## Snippet placement

A child theme or a site plugin hooked to `wp_head` / `wp_body_open`. If the theme has no child theme yet, recommend creating one before any PHP change.

## Never

- Invent option names, hook names, or switches for a theme without an adapter.
- Edit the parent theme.
