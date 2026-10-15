# WP-CLI recipes

Copy-paste reads and guarded writes. Every write goes through an adapter script that dry-runs by default and needs `apply` (`shared/safety.md`). Skills never pass `apply` themselves: approved changes run through `safe_write.py` (next section), which adds preflight, caps, the confirmation check, read-back, and the rollback file. The single-script commands below are for dry runs and for understanding what the runner calls. Paths: `S=../wp-detect/scripts` from any skill folder.

## Connecting

```bash
wp --path=/srv/www/site core version                   # local or on the server
wp --ssh=user@host/srv/www/site core version            # remote over SSH (needs WP-CLI on the server)
wp @staging core version                                # alias from wp-cli.yml
```

PHP scripts in this pack are sent on stdin, so they work remotely without copying files:

```bash
wp --ssh=user@host/srv/www/site eval-file - get post 42 < $S/seo_meta.php
```

Python helpers take the prefix as a string: `--wp "wp --ssh=user@host/srv/www/site"`.

Scripts print JSON between `-----BEGIN WP-SEO-GEO RESULT-----` and `-----END WP-SEO-GEO RESULT-----`. Plugins sometimes print PHP notices to stdout during shutdown (Elementor does on PHP 8.4); parse only between the markers. For quieter runs:

```bash
export WP_CLI_PHP_ARGS="-d memory_limit=512M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
```

Raw meta reads do not need plugins loaded and are faster and quieter with `--skip-plugins --skip-themes`. Anything that renders, uses a suite's API, or saves through a builder must load plugins.

## Stack and settings

```bash
python3 $S/fingerprint.py --wp "wp --path=/srv/site"           # full fingerprint (wp-detect)
wp eval-file $S/wp_object.php settings                         # blog_public, permalinks, front page, attachment pages, physical robots/llms files, public types
wp plugin list --status=active --fields=name,version
wp theme list --status=active --fields=name,version,parent  # parent column shows a child theme's parent
wp option get blog_public                                      # 0 = Discourage search engines
wp eval 'echo wp_get_environment_type();'
```

## Finding objects

```bash
wp eval-file $S/wp_object.php resolve "https://example.com/a-post/,https://example.com/product-category/x/"
wp eval-file $S/wp_object.php inventory 500                     # published posts and terms with URL, owner, words
wp post list --post_type=page --fields=ID,post_name,post_modified --format=csv
wp post list --post_type=post --name=my-slug --field=ID
wp term list product_cat --fields=term_id,slug,count
```

## Write runner

```bash
python3 $S/preflight.py --wp "wp --path=/srv/site" --areas seo,content       # PREFLIGHT block; exit 2 if an area is blocked
python3 $S/safe_write.py changes.json --wp "wp --path=/srv/site"            # dry run of every change in the file
python3 $S/safe_write.py changes.json --wp "wp --path=/srv/site" --apply --confirm "UpdraftPlus backup 09:00 today" --user admin
python3 $S/safe_write.py --rollback .wp-seo-geo/rollback-<host>-<time>.json --wp "wp --path=/srv/site"   # dry run of the undo
```

`changes.json` is `{"changes": [{"script": "seo_meta.php", "args": ["set", "post", "42", "title=New title"]}, ...]}`; allowed scripts are `seo_meta.php set`, `builder_content.php edit|rollback`, `woo_catalog.php set`, and `suite_settings.php robots|llms`. Records of every run are saved under `.wp-seo-geo/` (`dryrun-*`, `write-*`, `rollback-*`).

## SEO fields (any of the eight suites)

```bash
wp eval-file $S/seo_meta.php get post 42,43
wp eval-file $S/seo_meta.php get term 17
wp eval-file $S/seo_meta.php set post 42 title="New title" description="New description"          # dry run
wp eval-file $S/seo_meta.php set post 42 title="New title" description="New description" apply    # write, read back, rollback command
wp eval-file $S/seo_meta.php set post 42 noindex=default apply                                    # back to the template setting
```

`seo_meta.php` picks the active suite's keys and write path (AIOSEO's model, SureRank's API, Yoast's term option) and refuses when no suite, an unknown suite, or two suites are active. Do not write suite meta with `wp post meta update`; several suites need their own save path to refresh caches and tables.

## Suite robots.txt editor and llms.txt generator

```bash
wp eval-file $S/suite_settings.php get                                     # editor and generator state, physical robots.txt / llms.txt
wp eval-file $S/suite_settings.php robots b64:$(base64 < proposed.txt)    # dry run: before, after, diff
wp eval-file $S/suite_settings.php robots b64:... apply                    # write, prints the rollback command
wp eval-file $S/suite_settings.php llms on                                 # dry run; add apply. Rollback: llms off apply
wp eval-file $S/wp_object.php llms 50                                      # site identity and catalog-visible items for an llms.txt draft
```

One change set per run. Refuses robots writes when a physical `robots.txt` exists or the suite has no safe editor (Yoast, SEOPress free, SiteSEO, TSF).

## Content (builders)

```bash
wp eval-file $S/builder_content.php extract 42                                   # format, headings, text, images, links, FAQ blocks
wp eval-file $S/builder_content.php edit 42 json:'[{"op":"set_heading_level","find":"Widget Materials","level":"h2"}]'   # dry run
wp eval-file $S/builder_content.php edit 42 json:'[...]' apply --user=admin      # write (Elementor needs a user)
wp eval-file $S/builder_content.php rollback 42 b64:<rollback_data> apply --user=admin
```

For long edit lists, pass `b64:<base64 JSON>` (safe over SSH) or a file path on the WordPress host.

## WooCommerce

```bash
wp eval-file $S/woo_catalog.php products 200            # type, visibility, stock, description lengths, image alt gaps
wp eval-file $S/woo_catalog.php product 13              # one product; price, SKU, GTIN, stock are read-only context
wp eval-file $S/woo_catalog.php categories              # product counts, description words, thin flag
wp eval-file $S/woo_catalog.php indexation              # robots, canonical, sitemap membership for shop URLs
wp eval-file $S/woo_catalog.php set short 13 b64:<base64 text>        # dry run; add apply to write
wp eval-file $S/woo_catalog.php set catdesc 17 b64:<base64 text>
```

## Migration and leftovers

```bash
wp eval-file $S/migration_check.php summary
wp eval-file $S/migration_check.php compare 500 all
```

## Caches after a write

| Owner | Command or action |
|---|---|
| Elementor CSS | `wp elementor flush_css` (Elementor's own command; Confirmed on Elementor 4.3) |
| Object cache | `wp cache flush` only on staging or with the user's approval (it affects every visitor) |
| Rank Math sitemap | Cached files in `wp-content/uploads/rank-math/`; see `plugins/rankmath.md` before re-reading |
| TSF sitemap | Transient `cache_sitemap`; it must be cleared before re-reading (`plugins/seo-framework.md`). On staging, `wp transient delete --all` |
| Page cache plugins and host caches | Name the cache to the user; the pack does not purge third-party caches |

## Never

- `wp search-replace` across builder meta or the database.
- `wp post delete`, `wp term delete`, `wp option delete`, `wp db query` with `UPDATE` or `DELETE`, or `wp plugin deactivate` / `uninstall` on the user's behalf.
- Editing `wp-config.php` (`wp config set`) or `.htaccess`.
- `wp post meta update` on WooCommerce `_price`, `_regular_price`, `_sale_price`, `_stock`, `_stock_status`, `_sku`, or `_global_unique_id`.
