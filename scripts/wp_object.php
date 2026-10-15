<?php
/**
 * Map URLs to WordPress objects and list the public content inventory. Read-only.
 *
 *   wp eval-file wp_object.php resolve <url>[,<url>...]   # or resolve b64:<newline-separated urls>
 *   wp eval-file wp_object.php inventory [limit]          # published posts, pages, products, CPTs, and terms
 *   wp eval-file wp_object.php settings                   # core options that matter for SEO
 *   wp eval-file wp_object.php llms [limit]               # site identity and catalog-visible items for an llms.txt draft
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file wp_object.php ...\n" );
	exit( 1 );
}

function wwo_out( $data, $code = 0 ) {
	echo "-----BEGIN WP-SEO-GEO RESULT-----\n" . wp_json_encode( $data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n-----END WP-SEO-GEO RESULT-----\n";
	if ( $code ) {
		exit( $code );
	}
}

function wwo_owner( $id ) {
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
	return has_blocks( $c ) ? 'blocks' : 'classic';
}

function wwo_public_types() {
	$types = get_post_types( array( 'public' => true ), 'names' );
	// Builder template types are public for previews but are not meant to be indexed.
	foreach ( array( 'attachment', 'elementor_library', 'e-floating-buttons', 'bricks_template', 'et_pb_layout', 'et_template', 'et_theme_builder', 'et_header_layout', 'et_body_layout', 'et_footer_layout', 'blocks' ) as $t ) {
		unset( $types[ $t ] );
	}
	return array_values( $types );
}

/** Resolve one URL to the queried object, using the same rewrite rules as a real request. */
function wwo_resolve( $url ) {
	$home = home_url( '/' );
	if ( untrailingslashit( strtok( $url, '#' ) ) === untrailingslashit( $home ) ) {
		$front = (int) get_option( 'page_on_front' );
		return 'page' === get_option( 'show_on_front' ) && $front ? array( 'kind' => 'post', 'id' => $front, 'type' => 'page', 'front' => true ) : array( 'kind' => 'home', 'type' => 'posts-home' );
	}
	$id = url_to_postid( $url );
	if ( $id ) {
		return array( 'kind' => 'post', 'id' => $id, 'type' => get_post_type( $id ), 'status' => get_post_status( $id ), 'owner' => wwo_owner( $id ) );
	}
	$path = trim( (string) wp_parse_url( $url, PHP_URL_PATH ), '/' );
	parse_str( (string) wp_parse_url( $url, PHP_URL_QUERY ), $qv );
	global $wp_rewrite;
	$vars = array();
	foreach ( (array) $wp_rewrite->wp_rewrite_rules() as $match => $query ) {
		if ( preg_match( "#^$match#", $path, $m ) || preg_match( "#^$match#", urldecode( $path ), $m ) ) {
			$q = preg_replace( '!^.+\?!', '', $query );
			parse_str( WP_MatchesMapRegex::apply( $q, $m ), $vars );
			break;
		}
	}
	$vars = array_merge( $vars, $qv );
	foreach ( get_taxonomies( array( 'public' => true ), 'objects' ) as $tax ) {
		$qvar = $tax->query_var ? $tax->query_var : $tax->name;
		$slug = isset( $vars[ $qvar ] ) ? $vars[ $qvar ] : ( 'category' === $tax->name && isset( $vars['category_name'] ) ? $vars['category_name'] : ( 'post_tag' === $tax->name && isset( $vars['tag'] ) ? $vars['tag'] : null ) );
		if ( $slug ) {
			$slug = basename( $slug );
			$t    = get_term_by( 'slug', $slug, $tax->name );
			if ( $t ) {
				return array( 'kind' => 'term', 'id' => $t->term_id, 'type' => $tax->name, 'paged' => isset( $vars['paged'] ) ? (int) $vars['paged'] : 1 );
			}
		}
	}
	if ( isset( $vars['author_name'] ) || isset( $vars['author'] ) ) {
		return array( 'kind' => 'author', 'type' => 'author' );
	}
	if ( isset( $vars['year'] ) || isset( $vars['m'] ) ) {
		return array( 'kind' => 'date', 'type' => 'date' );
	}
	if ( isset( $vars['s'] ) ) {
		return array( 'kind' => 'search', 'type' => 'search' );
	}
	if ( isset( $vars['post_type'] ) && ! isset( $vars['name'] ) ) {
		$shop = function_exists( 'wc_get_page_id' ) && 'product' === $vars['post_type'] ? wc_get_page_id( 'shop' ) : 0;
		return $shop > 0 ? array( 'kind' => 'post', 'id' => $shop, 'type' => 'page', 'shop' => true ) : array( 'kind' => 'archive', 'type' => $vars['post_type'] );
	}
	if ( isset( $vars['attachment'] ) || isset( $vars['attachment_id'] ) ) {
		return array( 'kind' => 'attachment', 'type' => 'attachment' );
	}
	return array( 'kind' => 'unknown' );
}

$a   = isset( $args ) ? array_values( (array) $args ) : array();
$cmd = isset( $a[0] ) ? $a[0] : '';

switch ( $cmd ) {
	case 'resolve':
		$raw  = isset( $a[1] ) ? $a[1] : '';
		$list = 0 === strpos( $raw, 'b64:' ) ? preg_split( '/\R/', trim( (string) base64_decode( substr( $raw, 4 ) ) ) ) : explode( ',', $raw );
		$out  = array();
		foreach ( array_filter( array_map( 'trim', $list ) ) as $u ) {
			$out[ $u ] = wwo_resolve( $u );
		}
		wwo_out( array( 'objects' => $out ) );
		return;

	case 'inventory':
		$limit = isset( $a[1] ) && is_numeric( $a[1] ) ? (int) $a[1] : 2000;
		$rows  = array();
		$q     = new WP_Query(
			array(
				'post_type'      => wwo_public_types(),
				'post_status'    => 'publish',
				'posts_per_page' => $limit,
				'orderby'        => 'ID',
				'order'          => 'ASC',
				'no_found_rows'  => false,
				'fields'         => 'ids',
			)
		);
		foreach ( $q->posts as $id ) {
			$p      = get_post( $id );
			$rows[] = array(
				'kind'     => 'post',
				'id'       => $id,
				'type'     => $p->post_type,
				'url'      => get_permalink( $id ),
				'title'    => html_entity_decode( get_the_title( $id ), ENT_QUOTES ),
				'slug'     => $p->post_name,
				'modified' => $p->post_modified_gmt,
				'date'     => $p->post_date_gmt,
				'owner'    => wwo_owner( $id ),
				'words'    => str_word_count( wp_strip_all_tags( strip_shortcodes( $p->post_content ) ) ),
				'parent'   => $p->post_parent,
				'terms'    => array_values( array_filter( array_map( function ( $tax ) use ( $id ) {
					$t = wp_get_post_terms( $id, $tax, array( 'fields' => 'ids' ) );
					return is_wp_error( $t ) || ! $t ? null : array( $tax => $t );
				}, get_object_taxonomies( $p->post_type ) ) ) ),
			);
		}
		$terms = get_terms( array( 'taxonomy' => array_values( get_taxonomies( array( 'public' => true ) ) ), 'hide_empty' => false, 'number' => $limit ) );
		foreach ( is_wp_error( $terms ) ? array() : $terms as $t ) {
			if ( 'post_format' === $t->taxonomy ) {
				continue;
			}
			$rows[] = array(
				'kind'  => 'term',
				'id'    => $t->term_id,
				'type'  => $t->taxonomy,
				'url'   => get_term_link( $t ),
				'title' => html_entity_decode( $t->name, ENT_QUOTES ),
				'slug'  => $t->slug,
				'count' => (int) $t->count,
				'words' => str_word_count( wp_strip_all_tags( $t->description ) ),
				'parent' => $t->parent,
			);
		}
		wwo_out( array( 'home' => home_url( '/' ), 'total_posts' => (int) $q->found_posts, 'truncated' => $q->found_posts > count( $q->posts ), 'rows' => $rows ) );
		return;

	case 'llms':
		// Source data for an llms.txt draft: site identity plus published, catalog-visible items per public type and
		// non-empty public terms. Indexability (noindex, sitemap exclusion) is filtered by the caller against the sitemap.
		$limit   = isset( $a[1] ) && is_numeric( $a[1] ) ? (int) $a[1] : 50;
		$summary = function ( $text ) {
			$text = preg_replace( '#<h[1-6][^>]*>.*?</h[1-6]>#is', ' ', strip_shortcodes( (string) $text ) );
			$text = trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $text ) ) );
			return wp_trim_words( $text, 30, '...' );
		};
		$skip    = array();
		if ( function_exists( 'wc_get_page_id' ) ) {
			foreach ( array( 'cart', 'checkout', 'myaccount' ) as $pg ) {
				$skip[] = wc_get_page_id( $pg );
			}
		}
		$hide_oos = 'yes' === get_option( 'woocommerce_hide_out_of_stock_items' );
		$types    = array();
		foreach ( wwo_public_types() as $type ) {
			$obj  = get_post_type_object( $type );
			$args = array( 'post_type' => $type, 'post_status' => 'publish', 'posts_per_page' => $limit, 'has_password' => false, 'no_found_rows' => false );
			$args = 'page' === $type ? $args + array( 'orderby' => array( 'menu_order' => 'ASC', 'title' => 'ASC' ) ) : $args + array( 'orderby' => 'modified', 'order' => 'DESC' );
			if ( 'product' === $type ) {
				$args['tax_query'] = array( array( 'taxonomy' => 'product_visibility', 'field' => 'name', 'terms' => array_merge( array( 'exclude-from-catalog' ), $hide_oos ? array( 'outofstock' ) : array() ), 'operator' => 'NOT IN' ) );
			}
			$q     = new WP_Query( $args );
			$items = array();
			foreach ( $q->posts as $p ) {
				if ( in_array( $p->ID, $skip, true ) ) {
					continue;
				}
				if ( 'page' === $p->post_type && preg_match( '#wp:woocommerce/(cart|checkout|customer-account)|\[woocommerce_(cart|checkout|my_account)#', $p->post_content ) ) {
					continue; // Cart, checkout, and account pages, including ones left behind after WooCommerce was turned off.
				}
				$items[] = array(
					'id'       => $p->ID,
					'url'      => get_permalink( $p ),
					'title'    => html_entity_decode( get_the_title( $p ), ENT_QUOTES ),
					'summary'  => $summary( '' !== trim( $p->post_excerpt ) ? $p->post_excerpt : $p->post_content ),
					'modified' => $p->post_modified_gmt,
					'front'    => (int) get_option( 'page_on_front' ) === $p->ID,
				);
			}
			if ( $items ) {
				$types[] = array( 'type' => $type, 'label' => $obj->labels->name, 'total' => (int) $q->found_posts, 'items' => $items );
			}
		}
		$taxes = array();
		foreach ( array_diff( get_taxonomies( array( 'public' => true ) ), array( 'post_format', 'product_shipping_class' ) ) as $tax ) {
			$terms = get_terms( array( 'taxonomy' => $tax, 'hide_empty' => true, 'number' => $limit, 'orderby' => 'count', 'order' => 'DESC' ) );
			if ( is_wp_error( $terms ) || ! $terms ) {
				continue;
			}
			$taxes[] = array(
				'taxonomy' => $tax,
				'label'    => get_taxonomy( $tax )->labels->name,
				'items'    => array_map( function ( $t ) use ( $summary ) {
					return array( 'id' => $t->term_id, 'url' => get_term_link( $t ), 'title' => html_entity_decode( $t->name, ENT_QUOTES ), 'summary' => $summary( $t->description ), 'count' => (int) $t->count );
				}, $terms ),
			);
		}
		wwo_out(
			array(
				'site'       => array( 'name' => html_entity_decode( get_bloginfo( 'name' ), ENT_QUOTES ), 'tagline' => html_entity_decode( get_bloginfo( 'description' ), ENT_QUOTES ), 'home' => home_url( '/' ), 'language' => get_bloginfo( 'language' ) ),
				'shop'       => function_exists( 'wc_get_page_id' ) && wc_get_page_id( 'shop' ) > 0 ? get_permalink( wc_get_page_id( 'shop' ) ) : null,
				'types'      => $types,
				'taxonomies' => $taxes,
			)
		);
		return;

	case 'settings':
		if ( ! function_exists( 'get_home_path' ) ) {
			require_once ABSPATH . 'wp-admin/includes/file.php';
		}
		$roots       = array_unique( array( trailingslashit( ABSPATH ), trailingslashit( get_home_path() ) ) );
		$robots_file = (bool) array_filter( $roots, function ( $d ) {
			return file_exists( $d . 'robots.txt' );
		} );
		$llms_file   = (bool) array_filter( array_merge( $roots, array( trailingslashit( dirname( WP_CONTENT_DIR ) ) ) ), function ( $d ) {
			return file_exists( $d . 'llms.txt' );
		} );
		wwo_out(
			array(
				'home'                => home_url( '/' ),
				'siteurl'             => site_url( '/' ),
				'blog_public'         => (int) get_option( 'blog_public' ),
				'permalink_structure' => (string) get_option( 'permalink_structure' ),
				'category_base'       => (string) get_option( 'category_base' ),
				'tag_base'            => (string) get_option( 'tag_base' ),
				'show_on_front'       => get_option( 'show_on_front' ),
				'page_on_front'       => (int) get_option( 'page_on_front' ),
				'page_for_posts'      => (int) get_option( 'page_for_posts' ),
				'posts_per_page'      => (int) get_option( 'posts_per_page' ),
				'attachment_pages'    => (int) get_option( 'wp_attachment_pages_enabled', 1 ),
				'users_can_register'  => (int) get_option( 'users_can_register' ),
				'default_comment_status' => get_option( 'default_comment_status' ),
				'page_comments'       => (int) get_option( 'page_comments' ),
				'environment'         => function_exists( 'wp_get_environment_type' ) ? wp_get_environment_type() : 'production',
				'physical_robots_txt' => $robots_file,
				'physical_llms_txt'   => $llms_file,
				'core_sitemaps'       => (bool) apply_filters( 'wp_sitemaps_enabled', (bool) get_option( 'blog_public' ) ),
				'authors_with_posts'  => count( get_users( array( 'has_published_posts' => true, 'fields' => 'ID' ) ) ),
				'public_post_types'   => wwo_public_types(),
				'published_counts'    => array_map( function ( $t ) {
					return (int) wp_count_posts( $t )->publish;
				}, array_combine( wwo_public_types(), wwo_public_types() ) ),
				'public_taxonomies'   => array_values( array_diff( get_taxonomies( array( 'public' => true ) ), array( 'post_format' ) ) ),
				'wp_version'          => get_bloginfo( 'version' ),
			)
		);
		return;
}

wwo_out( array( 'error' => 'usage: resolve <url,...|b64:> | inventory [limit] | settings | llms [limit]' ), 1 );
