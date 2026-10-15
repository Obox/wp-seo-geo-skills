<?php
/**
 * WooCommerce adapter helper (references/plugins/woocommerce.md). Read-only except two text fields.
 *
 *   wp eval-file woo_catalog.php products [limit]          # catalog summary, one row per product
 *   wp eval-file woo_catalog.php product <id>              # one product in detail
 *   wp eval-file woo_catalog.php categories | tags         # product_cat or product_tag terms
 *   wp eval-file woo_catalog.php indexation [no-http]      # robots + sitemap membership for shop URLs
 *   wp eval-file woo_catalog.php set short <product_id> b64:<text> [apply]     # short description
 *   wp eval-file woo_catalog.php set catdesc <term_id> b64:<text> [apply]      # category description
 *
 * Long descriptions go through builder_content.php (post_content or the builder that owns it).
 * Product SEO fields go through seo_meta.php. Price, stock, SKU, GTIN, attributes, variations,
 * orders, and customers are never written by any script in this pack.
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file woo_catalog.php ...\n" );
	exit( 1 );
}

function wwc_out( $data, $code = 0 ) {
	echo "-----BEGIN WP-SEO-GEO RESULT-----\n" . wp_json_encode( $data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n-----END WP-SEO-GEO RESULT-----\n";
	if ( $code ) {
		exit( $code );
	}
}

if ( ! class_exists( 'WooCommerce' ) ) {
	wwc_out( array( 'error' => 'WooCommerce is not active' ), 2 );
}

function wwc_words( $html ) {
	$t = trim( wp_strip_all_tags( (string) $html ) );
	return '' === $t ? 0 : str_word_count( $t );
}

/** Hash of the visible text (case and whitespace folded) so identical descriptions can be grouped without printing them. */
function wwc_hash( $html ) {
	$t = strtolower( preg_replace( '/\s+/u', ' ', trim( wp_strip_all_tags( (string) $html ) ) ) );
	return '' === $t ? null : substr( sha1( $t ), 0, 12 );
}

function wwc_alt( $aid ) {
	return (string) get_post_meta( $aid, '_wp_attachment_image_alt', true );
}

function wwc_owner( $id ) {
	if ( 'builder' === get_post_meta( $id, '_elementor_edit_mode', true ) ) {
		return 'elementor';
	}
	if ( 'bricks' === get_post_meta( $id, '_bricks_editor_mode', true ) ) {
		return 'bricks';
	}
	$c = (string) get_post_field( 'post_content', $id );
	if ( false !== strpos( $c, '[et_pb_' ) || false !== strpos( $c, '<!-- wp:divi/' ) ) {
		return 'divi';
	}
	if ( preg_match( '/\[(ux_|section\b|row\b)/', $c ) ) {
		return 'flatsome';
	}
	return has_blocks( $c ) ? 'blocks' : 'classic';
}

function wwc_visibility( $p ) {
	return $p->get_catalog_visibility(); // visible, catalog, search, hidden
}

function wwc_row( $p ) {
	$id      = $p->get_id();
	$gallery = $p->get_gallery_image_ids();
	$thumb   = $p->get_image_id();
	$missing = array();
	foreach ( array_filter( array_merge( array( $thumb ), $gallery ) ) as $aid ) {
		if ( '' === trim( wwc_alt( $aid ) ) ) {
			$missing[] = (int) $aid;
		}
	}
	return array(
		'id'                  => $id,
		'name'                => $p->get_name(),
		'type'                => $p->get_type(),
		'status'              => $p->get_status(),
		'url'                 => get_permalink( $id ),
		'visibility'          => wwc_visibility( $p ),
		'stock_status'        => $p->get_stock_status(),
		'short_words'         => wwc_words( $p->get_short_description() ),
		'long_words'          => wwc_words( $p->get_description() ),
		'short_hash'          => wwc_hash( $p->get_short_description() ),
		'long_hash'           => wwc_hash( $p->get_description() ),
		'description_owner'   => wwc_owner( $id ),
		'images'              => count( array_filter( array_merge( array( $thumb ), $gallery ) ) ),
		'images_missing_alt'  => $missing,
		'categories'          => wp_get_post_terms( $id, 'product_cat', array( 'fields' => 'ids' ) ),
		'has_sku'             => '' !== $p->get_sku(),
		'has_gtin'            => method_exists( $p, 'get_global_unique_id' ) && '' !== (string) $p->get_global_unique_id(),
		'has_price'           => '' !== (string) $p->get_price(),
		'variations'          => $p->is_type( 'variable' ) ? count( $p->get_children() ) : 0,
	);
}

/** Fetch a URL from the server itself and summarise robots / canonical / JSON-LD types. */
function wwc_probe( $url ) {
	$r = wp_remote_get( $url, array( 'timeout' => 20, 'redirection' => 3, 'sslverify' => false, 'headers' => array( 'User-Agent' => 'wp-seo-geo/1 (+indexation)' ) ) );
	if ( is_wp_error( $r ) ) {
		return array( 'error' => $r->get_error_message() );
	}
	$html   = wp_remote_retrieve_body( $r );
	$robots = preg_match_all( '#<meta[^>]+name=["\']robots["\'][^>]*content=["\']([^"\']*)#i', $html, $m ) ? $m[1] : array();
	$xrob   = wp_remote_retrieve_header( $r, 'x-robots-tag' );
	$canon  = preg_match( '#<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)#i', $html, $c ) ? $c[1] : null;
	$title  = preg_match( '#<title[^>]*>(.*?)</title>#is', $html, $t ) ? html_entity_decode( trim( $t[1] ), ENT_QUOTES ) : null;
	$types  = array();
	if ( preg_match_all( '#<script[^>]+application/ld\+json[^>]*>(.*?)</script>#is', $html, $js ) ) {
		foreach ( $js[1] as $blob ) {
			if ( preg_match_all( '#"@type"\s*:\s*(\[[^\]]*\]|"[^"]+")#', $blob, $tm ) ) {
				foreach ( $tm[1] as $tv ) {
					$types = array_merge( $types, (array) json_decode( $tv, true ) );
				}
			}
		}
	}
	$joined = strtolower( implode( ',', $robots ) . ',' . ( is_array( $xrob ) ? implode( ',', $xrob ) : (string) $xrob ) );
	return array(
		'status'      => wp_remote_retrieve_response_code( $r ),
		'robots'      => $robots,
		'x_robots'    => $xrob ? $xrob : null,
		'noindex'     => false !== strpos( $joined, 'noindex' ),
		'canonical'   => $canon,
		'title'       => $title,
		'jsonld_types' => array_values( array_unique( $types ) ),
		'coming_soon' => false !== strpos( $html, 'woocommerce-coming-soon' ),
	);
}

/** All <loc> URLs reachable from the sitemap index (two levels), capped. */
function wwc_sitemap_urls( $limit = 5000 ) {
	$candidates = array( '/sitemap_index.xml', '/sitemap.xml', '/sitemaps.xml', '/wp-sitemap.xml' );
	foreach ( $candidates as $path ) {
		$r = wp_remote_get( home_url( $path ), array( 'timeout' => 20, 'sslverify' => false ) );
		if ( is_wp_error( $r ) || 200 !== wp_remote_retrieve_response_code( $r ) ) {
			continue;
		}
		$body = wp_remote_retrieve_body( $r );
		if ( ! preg_match_all( '#<loc>\s*(?:<!\[CDATA\[)?\s*([^<\s\]]+)#i', $body, $m ) ) {
			continue;
		}
		$urls     = array();
		$unlisted = array();
		if ( false !== stripos( $body, '<sitemapindex' ) ) {
			$children = array_map( 'html_entity_decode', $m[1] );
			// Some suites omit live child sitemaps from the index (seen with AIOSEO); probe the usual names too.
			$extra = array();
			foreach ( array( 'page', 'product', 'product_cat' ) as $type ) {
				$u = home_url( "/$type-sitemap.xml" );
				if ( ! in_array( $u, $children, true ) && ! preg_grep( '#[/_-]' . preg_quote( $type, '#' ) . '[-_]?sitemap#', $children ) ) {
					$extra[] = $u;
				}
			}
			foreach ( array_merge( $children, $extra ) as $child ) {
				$cr = wp_remote_get( $child, array( 'timeout' => 20, 'sslverify' => false, 'redirection' => 0 ) );
				if ( is_wp_error( $cr ) || 200 !== wp_remote_retrieve_response_code( $cr ) ) {
					continue;
				}
				$cb = wp_remote_retrieve_body( $cr );
				if ( false === stripos( $cb, '<urlset' ) || ! preg_match_all( '#<loc>\s*(?:<!\[CDATA\[)?\s*([^<\s\]]+)#i', $cb, $cm ) ) {
					continue;
				}
				if ( in_array( $child, $extra, true ) ) {
					$unlisted[] = $child;
				}
				$urls = array_merge( $urls, $cm[1] );
				if ( count( $urls ) >= $limit ) {
					break;
				}
			}
		} else {
			$urls = $m[1];
		}
		return array( 'index' => home_url( $path ), 'urls' => array_map( 'html_entity_decode', $urls ), 'unlisted_children' => $unlisted );
	}
	return array( 'index' => null, 'urls' => array() );
}

function wwc_load_text( $arg ) {
	if ( 0 === strpos( (string) $arg, 'b64:' ) ) {
		$t = base64_decode( substr( $arg, 4 ), true );
		return false === $t ? null : $t;
	}
	return null === $arg ? null : (string) $arg;
}

$a     = isset( $args ) ? array_values( (array) $args ) : array();
$cmd   = isset( $a[0] ) ? $a[0] : '';
$apply = in_array( 'apply', $a, true );

switch ( $cmd ) {
	case 'products':
		$limit = isset( $a[1] ) && is_numeric( $a[1] ) ? (int) $a[1] : 200;
		$ids   = wc_get_products( array( 'limit' => $limit, 'status' => array( 'publish', 'private', 'draft' ), 'return' => 'ids', 'orderby' => 'ID', 'order' => 'ASC' ) );
		$rows  = array();
		foreach ( $ids as $id ) {
			$rows[] = wwc_row( wc_get_product( $id ) );
		}
		$total = (int) array_sum( (array) wp_count_posts( 'product' ) );
		wwc_out( array( 'count' => count( $rows ), 'total_products' => $total, 'truncated' => $total > count( $rows ), 'products' => $rows ) );
		return;

	case 'product':
		$p = isset( $a[1] ) ? wc_get_product( (int) $a[1] ) : null;
		if ( ! $p || $p->is_type( 'variation' ) ) {
			wwc_out( array( 'error' => 'product not found (variations are read through their parent)' ), 1 );
		}
		$row               = wwc_row( $p );
		$row['short_description'] = $p->get_short_description();
		$row['long_description_text'] = wp_trim_words( wp_strip_all_tags( $p->get_description() ), 400 );
		$row['images_detail'] = array();
		foreach ( array_filter( array_merge( array( $p->get_image_id() ), $p->get_gallery_image_ids() ) ) as $i => $aid ) {
			$row['images_detail'][] = array( 'attachment_id' => (int) $aid, 'role' => 0 === $i && $p->get_image_id() ? 'featured' : 'gallery', 'url' => wp_get_attachment_url( $aid ), 'alt' => wwc_alt( $aid ) );
		}
		$row['tags']    = wp_get_post_terms( $p->get_id(), 'product_tag', array( 'fields' => 'names' ) );
		$row['context'] = array(
			'note'          => 'Read-only context for indexation and schema. Never rewrite or write these.',
			'sku'           => $p->get_sku(),
			'gtin'          => method_exists( $p, 'get_global_unique_id' ) ? $p->get_global_unique_id() : null,
			'price'         => $p->get_price(),
			'regular_price' => $p->get_regular_price(),
			'sale_price'    => $p->get_sale_price(),
			'stock_status'  => $p->get_stock_status(),
			'brand'         => taxonomy_exists( 'product_brand' ) ? wp_get_post_terms( $p->get_id(), 'product_brand', array( 'fields' => 'names' ) ) : null,
			'attributes'    => array_keys( $p->get_attributes() ),
		);
		if ( $p->is_type( 'variable' ) ) {
			$row['variation_note'] = 'Variation URLs (?attribute_*=) canonicalize to this product. Never retitle a variation.';
		}
		wwc_out( $row );
		return;

	case 'categories':
	case 'tags':
		$tax   = 'tags' === $cmd ? 'product_tag' : 'product_cat';
		$terms = get_terms( array( 'taxonomy' => $tax, 'hide_empty' => false ) );
		$rows  = array();
		foreach ( $terms as $t ) {
			$visible = (int) $t->count;
			$rows[]  = array(
				'id'           => $t->term_id,
				'name'         => $t->name,
				'slug'         => $t->slug,
				'url'          => get_term_link( $t ),
				'parent'       => $t->parent,
				'products'     => $visible,
				'desc_words'   => wwc_words( $t->description ),
				'display_type' => get_term_meta( $t->term_id, 'display_type', true ) ?: 'default',
				'thumbnail'    => (int) get_term_meta( $t->term_id, 'thumbnail_id', true ) ?: null,
				'thin'         => $visible < 3 || wwc_words( $t->description ) < 50,
			);
		}
		wwc_out( array( 'taxonomy' => $tax, 'count' => count( $rows ), 'note' => 'thin = fewer than 3 products or a description under 50 words. A signal to review, not a verdict.', 'categories' => $rows ) );
		return;

	case 'indexation':
		$http  = ! in_array( 'no-http', $a, true );
		$pages = array();
		foreach ( array( 'shop', 'cart', 'checkout', 'myaccount' ) as $key ) {
			$pid           = wc_get_page_id( $key );
			$pages[ $key ] = $pid > 0 ? array( 'id' => $pid, 'url' => get_permalink( $pid ), 'expected' => 'shop' === $key ? 'index' : 'noindex' ) : null;
		}
		$sample = wc_get_products( array( 'limit' => 1, 'status' => 'publish', 'visibility' => 'visible', 'stock_status' => 'instock', 'return' => 'ids', 'orderby' => 'date', 'order' => 'DESC' ) );
		if ( $sample ) {
			$pages['sample_product'] = array( 'id' => $sample[0], 'url' => get_permalink( $sample[0] ), 'expected' => 'index' );
		}
		$cat = get_terms( array( 'taxonomy' => 'product_cat', 'orderby' => 'count', 'order' => 'DESC', 'number' => 1, 'hide_empty' => true ) );
		if ( $cat && ! is_wp_error( $cat ) ) {
			$pages['sample_category'] = array( 'id' => $cat[0]->term_id, 'url' => get_term_link( $cat[0] ), 'expected' => 'index' );
		}
		$pages['product_search'] = array( 'url' => add_query_arg( array( 's' => 'test', 'post_type' => 'product' ), home_url( '/' ) ), 'expected' => 'noindex' );

		$special = array();
		$oos     = wc_get_products( array( 'limit' => 20, 'stock_status' => 'outofstock', 'status' => 'publish', 'return' => 'ids' ) );
		$hidden  = array();
		$partial = array();
		foreach ( wc_get_products( array( 'limit' => 200, 'status' => 'publish', 'return' => 'objects' ) ) as $p ) {
			$vis = $p->get_catalog_visibility();
			if ( 'hidden' === $vis ) {
				$hidden[] = $p->get_id();
			} elseif ( in_array( $vis, array( 'search', 'catalog' ), true ) ) {
				$partial[] = $p->get_id();
			}
		}
		foreach ( array( 'out_of_stock' => $oos, 'hidden' => array_slice( $hidden, 0, 20 ), 'partly_hidden' => array_slice( $partial, 0, 20 ) ) as $kind => $ids ) {
			foreach ( $ids as $id ) {
				$special[] = array( 'id' => $id, 'kind' => $kind, 'url' => get_permalink( $id ), 'expected' => 'decide' );
			}
		}
		$var = wc_get_products( array( 'limit' => 1, 'type' => 'variable', 'status' => 'publish', 'return' => 'ids' ) );
		if ( $var ) {
			$v      = wc_get_product( $var[0] );
			$attrs  = array_keys( $v->get_variation_attributes() );
			$vals   = $attrs ? $v->get_variation_attributes()[ $attrs[0] ] : array();
			$special[] = array( 'id' => $var[0], 'kind' => 'variation_url', 'url' => $attrs && $vals ? add_query_arg( 'attribute_' . sanitize_title( $attrs[0] ), reset( $vals ), get_permalink( $var[0] ) ) : null, 'expected' => 'canonical to parent' );
		}

		$result = array(
			'coming_soon'   => 'yes' === get_option( 'woocommerce_coming_soon' ),
			'store_pages_only' => 'yes' === get_option( 'woocommerce_store_pages_only' ),
			'pages'         => $pages,
			'special'       => $special,
			'private_count' => (int) wp_count_posts( 'product' )->private,
		);
		if ( $http ) {
			$sm             = wwc_sitemap_urls();
			$result['sitemap'] = array( 'index' => $sm['index'], 'urls' => count( $sm['urls'] ), 'unlisted_children' => isset( $sm['unlisted_children'] ) ? $sm['unlisted_children'] : array() );
			$norm           = function ( $u ) {
				return untrailingslashit( preg_replace( '#^https?://#', '', (string) $u ) );
			};
			$in_sitemap     = array_flip( array_map( $norm, $sm['urls'] ) );
			$findings       = array();
			$labels         = array( 'shop' => 'Shop page', 'cart' => 'Cart', 'checkout' => 'Checkout', 'myaccount' => 'My account', 'sample_product' => 'A sample product', 'sample_category' => 'A sample product category', 'product_search' => 'Product search' );
			foreach ( $result['pages'] as $key => &$pg ) {
				if ( ! $pg ) {
					continue;
				}
				$label = isset( $labels[ $key ] ) ? $labels[ $key ] : $key;
				$pg['rendered']   = wwc_probe( $pg['url'] );
				$pg['in_sitemap'] = isset( $in_sitemap[ $norm( $pg['url'] ) ] );
				if ( 'index' === $pg['expected'] && ! empty( $pg['rendered']['noindex'] ) ) {
					$findings[] = array( 'severity' => 'high', 'url' => $pg['url'], 'finding' => "$label is noindexed" );
				}
				if ( 'index' === $pg['expected'] && ! $pg['in_sitemap'] ) {
					$findings[] = array( 'severity' => 'medium', 'url' => $pg['url'], 'finding' => "$label is not in the sitemap (check that the sitemap includes this type, then clear the sitemap cache)" );
				}
				if ( 'noindex' === $pg['expected'] && empty( $pg['rendered']['noindex'] ) ) {
					$findings[] = array( 'severity' => 'high', 'url' => $pg['url'], 'finding' => "$label page is indexable" );
				}
				if ( 'noindex' === $pg['expected'] && $pg['in_sitemap'] ) {
					$findings[] = array( 'severity' => 'medium', 'url' => $pg['url'], 'finding' => "$label page is in the sitemap" );
				}
			}
			unset( $pg );
			foreach ( $result['special'] as &$sp ) {
				if ( ! $sp['url'] ) {
					continue;
				}
				$sp['rendered']   = wwc_probe( $sp['url'] );
				$sp['in_sitemap'] = isset( $in_sitemap[ $norm( $sp['url'] ) ] );
				if ( 'variation_url' === $sp['kind'] ) {
					$parent = get_permalink( $sp['id'] );
					if ( $norm( $sp['rendered']['canonical'] ) !== $norm( $parent ) ) {
						$findings[] = array( 'severity' => 'high', 'url' => $sp['url'], 'finding' => 'variation URL does not canonicalize to the parent product' );
					}
				} elseif ( empty( $sp['rendered']['noindex'] ) || $sp['in_sitemap'] ) {
					$findings[] = array( 'severity' => 'review', 'url' => $sp['url'], 'finding' => str_replace( '_', ' ', $sp['kind'] ) . ' product is ' . ( empty( $sp['rendered']['noindex'] ) ? 'indexable' : 'noindexed' ) . ( $sp['in_sitemap'] ? ' and in the sitemap' : '' ) . '. Decide whether it should be.' );
				}
			}
			unset( $sp );
			foreach ( $result['sitemap']['unlisted_children'] as $child ) {
				$findings[] = array( 'severity' => 'medium', 'url' => $child, 'finding' => 'child sitemap serves URLs but is not listed in the sitemap index; crawlers that start from the index will not see it' );
			}
			if ( $result['coming_soon'] ) {
				array_unshift( $findings, array( 'severity' => 'critical', 'url' => home_url( '/' ), 'finding' => 'Coming soon mode is on: crawlers see a placeholder on store pages' ) );
			}
			$result['findings'] = $findings;
		}
		wwc_out( $result );
		return;

	case 'set':
		$what = isset( $a[1] ) ? $a[1] : '';
		$id   = isset( $a[2] ) ? (int) $a[2] : 0;
		$text = isset( $a[3] ) && 'apply' !== $a[3] ? wwc_load_text( $a[3] ) : null;
		if ( ! in_array( $what, array( 'short', 'catdesc' ), true ) || ! $id || null === $text ) {
			wwc_out( array( 'error' => 'usage: set short <product_id> b64:<text> [apply] | set catdesc <term_id> b64:<text> [apply]. Other product fields are not writable here: long description via builder_content.php, SEO fields via seo_meta.php; price, stock, SKU, GTIN, attributes, and variations never.' ), 1 );
		}
		if ( 'short' === $what ) {
			$p = wc_get_product( $id );
			if ( ! $p || $p->is_type( 'variation' ) ) {
				wwc_out( array( 'error' => 'product not found, or a variation' ), 1 );
			}
			$before = $p->get_short_description();
			$row    = array( 'target' => "product $id", 'field' => 'short description (post_excerpt)', 'before' => $before, 'after' => $text );
			$note   = 'Some themes print the short description as a meta description (Hello Elementor) and many show it above the fold.';
			if ( ! $apply ) {
				wwc_out( array( 'mode' => 'dry-run', 'rows' => array( $row ), 'note' => $note ) );
				return;
			}
			$r = wp_update_post( array( 'ID' => $id, 'post_excerpt' => wp_slash( $text ) ), true );
			if ( is_wp_error( $r ) ) {
				wwc_out( array( 'error' => $r->get_error_message() ), 1 );
			}
			clean_post_cache( $id );
			$ok = get_post_field( 'post_excerpt', $id ) === $text;
			wwc_out( array( 'mode' => 'applied', 'rows' => array( $row ), 'readback' => $ok ? 'verified' : 'mismatch', 'rollback' => "wp eval-file woo_catalog.php set short $id b64:" . base64_encode( $before ) . ' apply' ), $ok ? 0 : 3 );
			return;
		}
		$t = get_term( $id, 'product_cat' );
		if ( ! $t || is_wp_error( $t ) ) {
			wwc_out( array( 'error' => 'product_cat term not found' ), 1 );
		}
		$row = array( 'target' => "product_cat $id", 'field' => 'term description', 'before' => $t->description, 'after' => $text );
		if ( ! $apply ) {
			wwc_out( array( 'mode' => 'dry-run', 'rows' => array( $row ), 'note' => 'Category descriptions print above or below the product grid depending on the theme. Some SEO suites use them as the meta description template (%term_description%).' ) );
			return;
		}
		$r = wp_update_term( $id, 'product_cat', array( 'description' => wp_slash( $text ) ) );
		if ( is_wp_error( $r ) ) {
			wwc_out( array( 'error' => $r->get_error_message() ), 1 );
		}
		clean_term_cache( $id, 'product_cat' );
		$stored = get_term( $id, 'product_cat' )->description;
		$plain  = function ( $h ) {
			return trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $h ) ) );
		};
		$ok   = $stored === $text || $plain( $stored ) === $plain( $text );
		$rb   = $stored === $text ? 'verified' : ( $ok ? 'verified (text matches; markup filtered on save, see stored)' : 'mismatch' );
		wwc_out( array( 'mode' => 'applied', 'rows' => array( $row ), 'stored' => $stored, 'readback' => $rb, 'rollback' => "wp eval-file woo_catalog.php set catdesc $id b64:" . base64_encode( $t->description ) . ' apply' ), $ok ? 0 : 3 );
		return;
}

wwc_out( array( 'error' => 'usage: products [limit] | product <id> | categories | tags | indexation [no-http] | set short|catdesc <id> b64:<text> [apply]' ), 1 );
