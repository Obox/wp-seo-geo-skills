# Core editor adapter (blocks and classic)

Implements [contract.md](contract.md) for posts with no page builder: block editor content and classic (pre-blocks) HTML in `post_content`. Tested: WordPress 7.1.3. Evidence: `evals/verify/results/builder-edit.txt`.

## Detect

`builder_content.php` reports `blocks` when `has_blocks( post_content )`, otherwise `classic`, unless an Elementor, Bricks, Divi, or Flatsome marker is present.

## Storage

- Everything is in `post_content`. Blocks are HTML wrapped in `<!-- wp:name {json attrs} -->` comments.
- `core/heading`: the level lives in **two places**, the comment attribute `"level"` (absent means 2) and the tag itself. Both must change together or the editor reports invalid content.
- `core/image`: alt is stored inline in the `<img alt="">` at insert time. Changing the attachment alt later does **not** update images already placed in posts (Confirmed: attachment alt set, rendered `alt=""` unchanged).
- `core/details`: `<summary>` plus inner blocks; treated as an FAQ candidate.
- SEO-suite FAQ blocks (`yoast/faq-block`, `rank-math/faq-block`) store questions in block attributes and emit FAQPage schema through the suite. The extractor marks them.
- Synced patterns (`core/block` with `ref`) and template parts live in other posts. The extractor reports what is in this post only.

## Read

`builder_content.php extract <id>`. On block themes, the H1 often comes from the `core/post-title` block in the template, not the content (see `../themes/block-themes.md`).

## Write

`wp_update_post` with the new `post_content` (Confirmed). This also creates a WordPress revision, which gives the user a second way to undo from the editor.

- `replace_text`: visible text only; tags, attributes, and block comments are skipped.
- `set_heading_level`: rewrites the tag and the `core/heading` comment attribute together (Confirmed: rendered level changed and rolled back cleanly). Classic content: the tag only.
- `set_alt`: updates the attachment, which fixes future inserts, featured images, and WooCommerce galleries, but not images already in this post.
- `set_inline_alt`: sets the alt on the one `<img>` whose `src` contains the given text (Confirmed: stored, rendered, rolled back). Use it together with `set_alt` when fixing an image that is already placed.
- Block count must stay the same, or the edit is refused.

## Never

- Rewrite whole `post_content` from a model's output. Edits are find-and-replace on visible text.
- Serialize blocks through a round trip that reformats markup the user did not ask to change.
