# Schema templates

JSON-LD templates copied from [geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude) `schema/` (MIT, © 2026 Zubair Trabzada; see `ATTRIBUTION.md`). The JSON files are unchanged; this README is new.

| File | Type | Use on WordPress |
|---|---|---|
| `organization.json` | Organization | Site-wide entity. Every first-class suite already emits one; map fields into the suite's Organization settings instead of adding a block |
| `local-business.json` | LocalBusiness | Local sites. Rank Math, AIOSEO, SEOPress, and Yoast offer it through paid local modules; check the adapter's free-versus-paid notes |
| `article-author.json` | Article + Person | Author entity and E-E-A-T fields. Extend the suite's Article and Person pieces |
| `product-ecommerce.json` | Product + Offer | Reference for fields the Product owner can express. On WooCommerce, the owner comes from `wp-detect`; see `../plugins/woocommerce.md` |
| `software-saas.json` | SoftwareApplication | SaaS product pages |
| `website-searchaction.json` | WebSite + SearchAction | Site search box. Most suites emit it already |

## How skills use these

These are field references, not blocks to paste. `wp-schema`:

1. Reads which system owns each entity from the fingerprint (`seo.schema_owner`, `woocommerce.product_schema_owner`, `theme.schema`).
2. Uses the owning suite's settings or its schema filter (listed in each `../plugins/<suite>.md`) to add missing fields to the existing graph.
3. Never adds a second Organization, WebSite, Article, or Product node next to the owner's node. A template is pasted as a standalone `<script type="application/ld+json">` only when the fingerprint shows no system emits that type, and only through a child theme or snippet the user controls.

Replace every `YOUR...`, `PRODUCT_...`, and placeholder URL. Do not ship a template with placeholder values; validate the result with Google's Rich Results Test or the Schema.org validator.
