---
name: wp-detect
description: >
  Fingerprints a WordPress site before any SEO or GEO work: which SEO plugin owns titles, canonicals, robots and schema
  (Yoast SEO, Rank Math, All in One SEO, SiteSEO, SureRank, SEOPress, The SEO Framework, Slim SEO, or another suite),
  WooCommerce and who emits Product schema, page builder (Elementor, Bricks, Divi, Flatsome), theme and child theme,
  versions, sitemap source, and conflicts such as two SEO plugins, theme schema duplicating plugin schema, or duplicate
  Product markup. Read-only. Every other wp-* skill runs this first. Use when the user asks "what SEO plugin is this
  site using", "check my WordPress stack", "why do I have duplicate schema", or before any WordPress SEO audit or edit.
license: MIT
---

# wp-detect

Produce the site fingerprint that every other skill in this pack reads. Nothing here writes to the site.

The shared library for the whole pack ships inside this skill: `references/` (adapters, safety, output rules, verification matrix) and `scripts/`. Other skills reach it as `../wp-detect/references/...` and `../wp-detect/scripts/...`.

## 1. Pick the access level

Follow `references/shared/access-levels.md`:

1. `wp core version` works in the session (locally, or with `--path` / `--ssh`): use **WP-CLI**.
2. The user has a site URL and has exported `WP_USER` and `WP_APP_PASSWORD`: use **REST**.
3. Otherwise: **URL only**.

Never ask for a password in chat. Ask the user to export it.

## 2. Run detection

```bash
# WP-CLI (authoritative). Works over SSH because the script is piped on stdin.
python3 scripts/fingerprint.py --wp "wp --path=/path/to/site"
python3 scripts/fingerprint.py --wp "wp --ssh=user@host/path/to/site"

# REST or URL only (inferred from public output; REST adds exact plugin and theme lists)
python3 scripts/fingerprint.py --url https://example.com
```

The fingerprint is saved to `.wp-seo-geo/fingerprint-<host>.json` and a summary is printed. Reuse the saved file for the rest of the session unless plugins or themes change.

Without Python, run `wp eval-file scripts/detect.php` and take the JSON between the `-----BEGIN WP-SEO-GEO FINGERPRINT-----` and `-----END ...-----` lines. Without WP-CLI or Python, fetch the home page, one post, one product, `/robots.txt`, `/wp-json/`, and the sitemap candidates, and apply the signature table in `references/verification-matrix.md` section 1 by hand.

The JSON shape and every field are defined in `references/shared/fingerprint.md`.

## 3. Interpret

| Field | Meaning | Next |
|---|---|---|
| `seo.adapter` | SEO suite adapter to load | `references/plugins/<adapter>.md` (`none`: core output only; `generic`: read-only) |
| `seo.state = not-configured` | Rank Math active but prints nothing until its setup wizard is completed or skipped | Tell the user before auditing titles; it explains "missing" meta |
| `woocommerce.active` | Shop present | Load `references/plugins/woocommerce.md`; shop checks go to `wp-ecommerce-seo` |
| `woocommerce.product_schema_owner` | Who prints Product JSON-LD (`rendered` = seen on a product page, `rule` = inferred) | Schema work extends this owner only |
| `builders.active`, `builders.usage` | Builders installed and how many published posts each one stores | For a given post, load the builder adapter matching that post's storage |
| `theme.adapter` | Theme adapter | `references/themes/<adapter>.md` (`divi`, `bricks`: the builder file) |
| `theme.schema`, `theme.rendered.microdata` | Theme schema output and its off switch | Feeds the theme-schema conflict |
| `conflicts[]` | Problems only `wp-detect` reports | Always shown to the user, whatever they asked |
| `writes` | Which write categories are allowed | A skill must not write in a category that is `false` |
| `unknown[]` | Not determinable at this access level | List under "Not checked" |

Conflict codes and what they block are in `references/shared/fingerprint.md`. Explain each one in plain words, name the owner that should fix it, and point to the supported switch from the relevant adapter. Do not fix a conflict here.

## 4. Report

Use `references/shared/output.md`. For a detection-only request:

1. The stack line printed by `fingerprint.py`.
2. Conflicts, most severe first, each with the fix owner and the adapter's supported switch.
3. Which skills apply next (for example: shop detected, so `wp-ecommerce-seo`; Elementor pages, so builder-aware extraction in `wp-seo-page` and `wp-content-refresh`).
4. Not determined at this access level.

## Rules

- Detection uses **active** plugins. Leftover tables from a removed suite (`wp_yoast_*`, `wp_rank_math_*`, `wp_aioseo_*`) mean nothing on their own; `wp-migration-check` handles leftover data.
- URL-only results are inferences. Say so.
- Paid add-ons (Yoast Premium, Rank Math Pro, AIOSEO Pro, SEOPress Pro, and so on) are visible only through WP-CLI or the REST plugin list. Until then, skills assume the free feature set.
- Claims about Bricks, Divi, Flatsome, and paid add-ons are Docs-only in `references/verification-matrix.md`; label them so in reports.
