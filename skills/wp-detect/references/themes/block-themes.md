# Twenty Twenty-Five and bundled block themes

Implements [contract.md](contract.md) for Twenty Twenty-Five and the other bundled block themes (Twenty Twenty-Four, Twenty Twenty-Three, Twenty Twenty-Two). Classic bundled themes (Twenty Twenty-One and older) use [generic.md](generic.md). Tested: Twenty Twenty-Five 1.5. Evidence: matrix section 7.

## Detect

Template `twentytwentyfive` (or another bundled block theme); `wp_is_block_theme()` is true. The fingerprint sets `theme.block_theme` and maps these to the `block-themes` adapter.

## H1

Comes from the **template**, not the content. Twenty Twenty-Five's `single.html` and `page.html` use `<!-- wp:post-title {"level":1} /-->` (Confirmed). Archives use `query-title`, which prints `Category: X` (with a colon; Confirmed). If the post content also starts with an H1 heading block, the page has two.

Changing the template's title level is a Site Editor change (it saves a `wp_template` post that overrides the theme file). Recommend it to the user; do not write templates in v1.

## Schema

None (Confirmed).

## Breadcrumbs

None. Add the SEO suite's breadcrumb block (Yoast, Rank Math, AIOSEO, and others provide one) to the template in the Site Editor.

## Template parts

Header and footer are template parts (`parts/header.html`, `parts/footer.html`, and variants). Edited copies live in the database as `wp_template_part` posts and override the files. A heading or link that appears on every page lives there.

## Snippet placement

A child theme (`functions.php` hooked to `wp_head` / `wp_body_open`), a site plugin, or a block pattern for visible content. Block themes have no theme-specific hooks.

## Performance settings

Fonts are declared in `theme.json` and served locally by WordPress (Font Library), so there is no remote Google Fonts request by default (Docs-only for older bundled themes). No theme lazy-loading option; WordPress core adds `loading="lazy"`.

## Never

- Edit the theme's `templates/` or `parts/` files; they are replaced on update.
- Write `wp_template` or `wp_template_part` posts in v1.
