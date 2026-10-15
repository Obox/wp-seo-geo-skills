# Theme contract

The theme decides three things SEO skills keep tripping over: which element is the H1, whether the page carries a second layer of schema (usually microdata), and whether visible breadcrumbs come from the theme or the SEO suite. It also decides where a snippet can safely go. Every theme file in this folder answers the same questions.

Adapters: [Hello Elementor](hello-elementor.md), [Astra](astra.md), [GeneratePress](generatepress.md), [Kadence](kadence.md), [OceanWP](oceanwp.md), [Blocksy](blocksy.md), [Neve](neve.md), [Flatsome](flatsome.md), [Twenty Twenty-Five and bundled block themes](block-themes.md). Divi and Bricks: their builder files (`../builders/divi.md`, `../builders/bricks.md`). Everything else: [generic.md](generic.md).

## What each theme file answers

1. **Detect.** Template (parent) slug, child theme, version. The fingerprint's `theme` block already carries these, plus `schema`, `breadcrumbs`, `meta_description` (where relevant), and `notes`.
2. **H1.** Which element prints the H1 on single posts, pages, products, and archives, and how to change it.
3. **Schema.** What the theme emits (microdata or JSON-LD) and the supported switch to turn it off so the SEO suite owns structured data.
4. **Breadcrumbs.** Theme breadcrumbs, and whether the theme can hand them to the SEO suite.
5. **Other SEO output.** Anything else the theme prints into `<head>` (meta description, Open Graph).
6. **Snippet placement.** Hooks or settings for head and body snippets, and the child theme name. Parent theme files are never edited.
7. **Performance settings.** Font loading, CSS output, lazy loading: where they are stored and how to read them. Reading is in scope; changing them is not, unless the user asks.
8. **Never.**
9. **Evidence.**

## Shared rules

- **The SEO suite owns structured data.** When the theme prints microdata next to the suite's JSON-LD (`theme-schema-duplicate`), recommend the theme's documented switch. Do not flip it yourself; it is a settings change.
- **Read the H1 from the rendered page**, then use the theme file to say where it comes from. Stored content (`../builders/contract.md`) says where to edit text, not which element the theme promotes to H1.
- **Snippets go in a child theme, a documented hook in a site plugin, or the theme's own code setting.** Never in the parent theme, which an update overwrites.
- **Recommend a child theme** for any PHP change. If none exists, say so and give the child theme slug the theme vendor documents.
- **Performance settings are context.** A Core Web Vitals finding can cite them ("fonts load from Google, Astra's local-fonts option is off") without changing them.

## Reading theme settings

| Storage | Read with |
|---|---|
| Theme mods | `wp theme mod get <key>` (active theme) or `wp option get theme_mods_<stylesheet> --format=json` |
| Theme option arrays | `wp option get <option> --format=json` |
| Filters | Can only be evaluated in PHP: `wp eval 'var_dump( apply_filters( "<filter>", <default> ) );'` |

The fingerprint already evaluates each first-class theme's schema and breadcrumb switches (`scripts/detect.php`), so skills normally read `fingerprint.theme` instead of running these.

## Evidence

Matrix section 7, `evals/verify/results/theme-<theme>-none.json` and `theme-<theme>-wordpress-seo.json` (single post and category archive, without and with Yoast). Tested versions are listed in each file.
