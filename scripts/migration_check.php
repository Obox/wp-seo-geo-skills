<?php
/**
 * SEO suite migration check (references/migration-map.md). Read-only.
 *
 *   wp eval-file migration_check.php summary                    # which suites left data behind
 *   wp eval-file migration_check.php compare [limit] [post|term|all]
 *
 * Reads every suite's raw storage whether or not the plugin is active, so leftovers from a
 * previous suite are visible after a switch. Compares those values with the active suite's
 * values field by field: title, description, canonical, robots, focus keyword, Open Graph.
 * Never writes. Copying values is done per object with seo_meta.php after review.
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file migration_check.php ...\n" );
	exit( 1 );
}

function wmc_out( $data, $code = 0 ) {
	echo "-----BEGIN WP-SEO-GEO RESULT-----\n" . wp_json_encode( $data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n-----END WP-SEO-GEO RESULT-----\n";
	if ( $code ) {
		exit( $code );
	}
}

const WMC_SUITES = array(
	'yoast'         => 'WPSEO_VERSION',
	'rankmath'      => 'RANK_MATH_VERSION',
	'aioseo'        => 'AIOSEO_VERSION',
	'siteseo'       => 'SITESEO_VERSION',
	'surerank'      => 'SURERANK_VERSION',
	'seopress'      => 'SEOPRESS_VERSION',
	'seo-framework' => 'THE_SEO_FRAMEWORK_VERSION',
	'slim-seo'      => 'SLIM_SEO_VER',
);

// Meta keys whose presence (non-empty) means the suite stored something for the object.
const WMC_POST_KEYS = array(
	'yoast'         => array( '_yoast_wpseo_title', '_yoast_wpseo_metadesc', '_yoast_wpseo_canonical', '_yoast_wpseo_meta-robots-noindex', '_yoast_wpseo_meta-robots-nofollow', '_yoast_wpseo_focuskw', '_yoast_wpseo_opengraph-title', '_yoast_wpseo_opengraph-description' ),
	'rankmath'      => array( 'rank_math_title', 'rank_math_description', 'rank_math_canonical_url', 'rank_math_robots', 'rank_math_focus_keyword', 'rank_math_facebook_title', 'rank_math_facebook_description' ),
	'seopress'      => array( '_seopress_titles_title', '_seopress_titles_desc', '_seopress_robots_canonical', '_seopress_robots_index', '_seopress_robots_follow', '_seopress_analysis_target_kw', '_seopress_social_fb_title', '_seopress_social_fb_desc' ),
	'siteseo'       => array( '_siteseo_titles_title', '_siteseo_titles_desc', '_siteseo_robots_canonical', '_siteseo_robots_index', '_siteseo_robots_follow' ),
	'seo-framework' => array( '_genesis_title', '_genesis_description', '_genesis_canonical_uri', '_genesis_noindex', '_genesis_nofollow', '_open_graph_title', '_open_graph_description' ),
	'slim-seo'      => array( 'slim_seo' ),
	'surerank'      => array( 'surerank_settings_general', 'surerank_settings_post_no_index', 'surerank_settings_post_no_follow' ),
);

const WMC_TERM_KEYS = array(
	'rankmath'      => array( 'rank_math_title', 'rank_math_description', 'rank_math_canonical_url', 'rank_math_robots', 'rank_math_focus_keyword' ),
	'seopress'      => array( '_seopress_titles_title', '_seopress_titles_desc', '_seopress_robots_canonical', '_seopress_robots_index' ),
	'siteseo'       => array( '_siteseo_titles_title', '_siteseo_titles_desc', '_siteseo_robots_canonical', '_siteseo_robots_index' ),
	'seo-framework' => array( 'autodescription-term-settings' ),
	'slim-seo'      => array( 'slim_seo' ),
	'surerank'      => array( 'surerank_settings_general', 'surerank_settings_post_no_index' ),
);

// Title/description variable syntax per suite. A stored value in another suite's syntax renders literally.
const WMC_VARS = array(
	'double_percent' => array( 'pattern' => '/%%[a-z0-9_]+%%/i', 'suites' => array( 'yoast', 'seopress', 'siteseo' ) ),
	'single_percent' => array( 'pattern' => '/(?<!%)%[a-z][a-z0-9_]*%(?!%)/i', 'suites' => array( 'rankmath', 'surerank' ) ),
	'hash'           => array( 'pattern' => '/(?<![&\w])#(post_title|site_title|separator_sa|tagline|post_excerpt|taxonomy_title|author_name|current_year|page_number|permalink|category_title|post_date)\b/i', 'suites' => array( 'aioseo' ) ),
	'mustache'       => array( 'pattern' => '/\{\{\s*[a-z_.]+\s*\}\}/i', 'suites' => array( 'slim-seo' ) ),
);

const WMC_FIELDS = array( 'title', 'description', 'canonical', 'noindex', 'nofollow', 'focus_keyword', 'og_title', 'og_description' );

function wmc_active() {
	$on = array();
	foreach ( WMC_SUITES as $s => $c ) {
		if ( defined( $c ) ) {
			$on[] = $s;
		}
	}
	return $on;
}

function wmc_table( $name ) {
	global $wpdb;
	$t = $wpdb->prefix . $name;
	$suppress = $wpdb->suppress_errors( true );
	$ok = null !== $wpdb->get_var( "SELECT 1 FROM $t LIMIT 1" ) || '' === $wpdb->last_error;
	$wpdb->suppress_errors( $suppress );
	return $ok ? $t : null;
}

function wmc_meta( $kind, $id, $key ) {
	return 'term' === $kind ? get_term_meta( $id, $key, true ) : get_post_meta( $id, $key, true );
}

function wmc_s( $v ) {
	return is_scalar( $v ) ? trim( (string) $v ) : '';
}

/** Raw read of one suite's stored values. Returns null when the suite has nothing for the object. */
function wmc_read( $suite, $kind, $id ) {
	global $wpdb;
	$f = array_fill_keys( WMC_FIELDS, null );
	switch ( $suite ) {
		case 'yoast':
			if ( 'term' === $kind ) {
				$t   = get_term( $id );
				$all = get_option( 'wpseo_taxonomy_meta', array() );
				$row = ( $t && ! is_wp_error( $t ) && isset( $all[ $t->taxonomy ][ $id ] ) ) ? $all[ $t->taxonomy ][ $id ] : null;
				if ( ! $row ) {
					return null;
				}
				$f['title']          = wmc_s( $row['wpseo_title'] ?? '' );
				$f['description']    = wmc_s( $row['wpseo_desc'] ?? '' );
				$f['canonical']      = wmc_s( $row['wpseo_canonical'] ?? '' );
				$f['focus_keyword']  = wmc_s( $row['wpseo_focuskw'] ?? '' );
				$f['og_title']       = wmc_s( $row['wpseo_opengraph-title'] ?? '' );
				$f['og_description'] = wmc_s( $row['wpseo_opengraph-description'] ?? '' );
				$ni                  = $row['wpseo_noindex'] ?? 'default';
				$f['noindex']        = 'noindex' === $ni ? true : ( 'index' === $ni ? false : null );
				break;
			}
			$ni                  = (string) get_post_meta( $id, '_yoast_wpseo_meta-robots-noindex', true );
			$f['title']          = wmc_s( get_post_meta( $id, '_yoast_wpseo_title', true ) );
			$f['description']    = wmc_s( get_post_meta( $id, '_yoast_wpseo_metadesc', true ) );
			$f['canonical']      = wmc_s( get_post_meta( $id, '_yoast_wpseo_canonical', true ) );
			$f['focus_keyword']  = wmc_s( get_post_meta( $id, '_yoast_wpseo_focuskw', true ) );
			$f['og_title']       = wmc_s( get_post_meta( $id, '_yoast_wpseo_opengraph-title', true ) );
			$f['og_description'] = wmc_s( get_post_meta( $id, '_yoast_wpseo_opengraph-description', true ) );
			$f['noindex']        = '1' === $ni ? true : ( '2' === $ni ? false : null );
			$f['nofollow']       = '1' === (string) get_post_meta( $id, '_yoast_wpseo_meta-robots-nofollow', true ) ? true : null;
			break;

		case 'rankmath':
			$f['title']         = wmc_s( wmc_meta( $kind, $id, 'rank_math_title' ) );
			$f['description']   = wmc_s( wmc_meta( $kind, $id, 'rank_math_description' ) );
			$f['canonical']     = wmc_s( wmc_meta( $kind, $id, 'rank_math_canonical_url' ) );
			$f['focus_keyword'] = wmc_s( wmc_meta( $kind, $id, 'rank_math_focus_keyword' ) );
			if ( 'post' === $kind ) {
				$f['og_title']       = wmc_s( get_post_meta( $id, 'rank_math_facebook_title', true ) );
				$f['og_description'] = wmc_s( get_post_meta( $id, 'rank_math_facebook_description', true ) );
			}
			$r             = (array) wmc_meta( $kind, $id, 'rank_math_robots' );
			$f['noindex']  = in_array( 'noindex', $r, true ) ? true : ( in_array( 'index', $r, true ) ? false : null );
			$f['nofollow'] = in_array( 'nofollow', $r, true ) ? true : null;
			break;

		case 'aioseo':
			$t = wmc_table( 'term' === $kind ? 'aioseo_terms' : 'aioseo_posts' );
			if ( ! $t ) {
				return null;
			}
			$col = 'term' === $kind ? 'term_id' : 'post_id';
			$row = $wpdb->get_row( $wpdb->prepare( "SELECT * FROM $t WHERE $col = %d", $id ), ARRAY_A );
			if ( ! $row ) {
				return null;
			}
			$f['title']       = wmc_s( $row['title'] ?? '' );
			$f['description'] = wmc_s( $row['description'] ?? '' );
			$f['canonical']   = wmc_s( $row['canonical_url'] ?? '' );
			$fk               = wmc_s( $row['focus_keyword'] ?? '' );
			if ( '' === $fk && ! empty( $row['keyphrases'] ) ) {
				$kp = json_decode( $row['keyphrases'], true );
				$fk = wmc_s( $kp['focus']['keyphrase'] ?? '' );
			}
			$f['focus_keyword']  = $fk;
			$f['og_title']       = wmc_s( $row['og_title'] ?? '' );
			$f['og_description'] = wmc_s( $row['og_description'] ?? '' );
			$default             = ! empty( $row['robots_default'] );
			$f['noindex']        = $default ? null : (bool) ( $row['robots_noindex'] ?? false );
			$f['nofollow']       = $default ? null : ( ! empty( $row['robots_nofollow'] ) ? true : null );
			break;

		case 'seopress':
		case 'siteseo':
			$p                = 'seopress' === $suite ? '_seopress_' : '_siteseo_';
			$f['title']       = wmc_s( wmc_meta( $kind, $id, $p . 'titles_title' ) );
			$f['description'] = wmc_s( wmc_meta( $kind, $id, $p . 'titles_desc' ) );
			$f['canonical']   = wmc_s( wmc_meta( $kind, $id, $p . 'robots_canonical' ) );
			$f['noindex']     = 'yes' === wmc_meta( $kind, $id, $p . 'robots_index' ) ? true : null;
			$f['nofollow']    = 'yes' === wmc_meta( $kind, $id, $p . 'robots_follow' ) ? true : null;
			if ( 'post' === $kind && 'seopress' === $suite ) {
				$f['focus_keyword']  = wmc_s( get_post_meta( $id, '_seopress_analysis_target_kw', true ) );
				$f['og_title']       = wmc_s( get_post_meta( $id, '_seopress_social_fb_title', true ) );
				$f['og_description'] = wmc_s( get_post_meta( $id, '_seopress_social_fb_desc', true ) );
			}
			break;

		case 'seo-framework':
			if ( 'term' === $kind ) {
				$m = (array) get_term_meta( $id, 'autodescription-term-settings', true );
				$f['title']       = wmc_s( $m['doctitle'] ?? '' );
				$f['description'] = wmc_s( $m['description'] ?? '' );
				$f['canonical']   = wmc_s( $m['canonical'] ?? '' );
				foreach ( array( 'noindex', 'nofollow' ) as $k ) {
					$v       = (int) ( $m[ $k ] ?? 0 );
					$f[ $k ] = 1 === $v ? true : ( -1 === $v ? false : null );
				}
				break;
			}
			$f['title']          = wmc_s( get_post_meta( $id, '_genesis_title', true ) );
			$f['description']    = wmc_s( get_post_meta( $id, '_genesis_description', true ) );
			$f['canonical']      = wmc_s( get_post_meta( $id, '_genesis_canonical_uri', true ) );
			$f['og_title']       = wmc_s( get_post_meta( $id, '_open_graph_title', true ) );
			$f['og_description'] = wmc_s( get_post_meta( $id, '_open_graph_description', true ) );
			foreach ( array( 'noindex' => '_genesis_noindex', 'nofollow' => '_genesis_nofollow' ) as $k => $key ) {
				$v       = (int) get_post_meta( $id, $key, true );
				$f[ $k ] = 1 === $v ? true : ( -1 === $v ? false : null );
			}
			break;

		case 'slim-seo':
			$m                = (array) wmc_meta( $kind, $id, 'slim_seo' );
			$f['title']       = wmc_s( $m['title'] ?? '' );
			$f['description'] = wmc_s( $m['description'] ?? '' );
			$f['canonical']   = wmc_s( $m['canonical'] ?? '' );
			$f['noindex']     = ! empty( $m['noindex'] ) ? true : null;
			break;

		case 'surerank':
			$g                = (array) wmc_meta( $kind, $id, 'surerank_settings_general' );
			$f['title']       = wmc_s( $g['page_title'] ?? '' );
			$f['description'] = wmc_s( $g['page_description'] ?? '' );
			$f['canonical']   = wmc_s( $g['canonical_url'] ?? '' );
			$ni               = wmc_meta( $kind, $id, 'surerank_settings_post_no_index' );
			$f['noindex']     = 'yes' === $ni ? true : ( 'no' === $ni ? false : null );
			$f['nofollow']    = 'yes' === wmc_meta( $kind, $id, 'surerank_settings_post_no_follow' ) ? true : null;
			break;
	}
	foreach ( $f as $v ) {
		if ( null !== $v && '' !== $v ) {
			return $f;
		}
	}
	return null;
}

function wmc_norm( $field, $v ) {
	if ( null === $v || '' === $v ) {
		return '';
	}
	if ( is_bool( $v ) ) {
		return $v ? 'true' : 'false';
	}
	$v = preg_replace( '/\s+/u', ' ', trim( (string) $v ) );
	return 'canonical' === $field ? untrailingslashit( strtolower( $v ) ) : $v;
}

function wmc_foreign_vars( $active, $value ) {
	$hits = array();
	foreach ( WMC_VARS as $name => $spec ) {
		if ( in_array( $active, $spec['suites'], true ) ) {
			continue;
		}
		if ( preg_match_all( $spec['pattern'], (string) $value, $m ) ) {
			$hits = array_merge( $hits, array_slice( array_unique( $m[0] ), 0, 3 ) );
		}
	}
	return $hits;
}

function wmc_post_ids( $suite, $limit ) {
	global $wpdb;
	if ( 'aioseo' === $suite ) {
		$t = wmc_table( 'aioseo_posts' );
		if ( ! $t ) {
			return array();
		}
		return array_map( 'intval', $wpdb->get_col( $wpdb->prepare(
			"SELECT a.post_id FROM $t a JOIN {$wpdb->posts} p ON p.ID = a.post_id WHERE p.post_status IN ('publish','private','draft','future','pending')
			 AND ( COALESCE(a.title,'') <> '' OR COALESCE(a.description,'') <> '' OR COALESCE(a.canonical_url,'') <> '' OR a.robots_default = 0 OR COALESCE(a.focus_keyword,'') <> '' OR COALESCE(a.og_title,'') <> '' )
			 ORDER BY a.post_id LIMIT %d", $limit ) ) );
	}
	$keys = WMC_POST_KEYS[ $suite ] ?? array();
	if ( ! $keys ) {
		return array();
	}
	$in = implode( ',', array_fill( 0, count( $keys ), '%s' ) );
	return array_map( 'intval', $wpdb->get_col( $wpdb->prepare(
		"SELECT DISTINCT m.post_id FROM {$wpdb->postmeta} m JOIN {$wpdb->posts} p ON p.ID = m.post_id
		 WHERE m.meta_key IN ($in) AND m.meta_value <> '' AND p.post_status IN ('publish','private','draft','future','pending') AND p.post_type NOT IN ('revision','nav_menu_item')
		 ORDER BY m.post_id LIMIT %d", array_merge( $keys, array( $limit ) ) ) ) );
}

function wmc_term_ids( $suite, $limit ) {
	global $wpdb;
	if ( 'yoast' === $suite ) {
		$ids = array();
		foreach ( (array) get_option( 'wpseo_taxonomy_meta', array() ) as $tax => $rows ) {
			foreach ( (array) $rows as $id => $row ) {
				if ( is_array( $row ) && array_filter( $row, 'strlen' ) ) {
					$ids[] = (int) $id;
				}
			}
		}
		return array_slice( $ids, 0, $limit );
	}
	if ( 'aioseo' === $suite ) {
		$t = wmc_table( 'aioseo_terms' );
		return $t ? array_map( 'intval', $wpdb->get_col( $wpdb->prepare( "SELECT term_id FROM $t WHERE COALESCE(title,'') <> '' OR COALESCE(description,'') <> '' LIMIT %d", $limit ) ) ) : array();
	}
	$keys = WMC_TERM_KEYS[ $suite ] ?? array();
	if ( ! $keys ) {
		return array();
	}
	$in = implode( ',', array_fill( 0, count( $keys ), '%s' ) );
	return array_map( 'intval', $wpdb->get_col( $wpdb->prepare(
		"SELECT DISTINCT term_id FROM {$wpdb->termmeta} WHERE meta_key IN ($in) AND meta_value <> '' ORDER BY term_id LIMIT %d", array_merge( $keys, array( $limit ) ) ) ) );
}

function wmc_redirect_stores() {
	global $wpdb;
	$out = array();
	foreach ( array( 'rank_math_redirections' => 'Rank Math', 'aioseo_redirects' => 'AIOSEO Pro', 'redirection_items' => 'Redirection plugin', 'surerank_redirects' => 'SureRank' ) as $table => $label ) {
		$t = wmc_table( $table );
		if ( $t ) {
			$out[] = array( 'store' => "table {$wpdb->prefix}$table", 'owner' => $label, 'rows' => (int) $wpdb->get_var( "SELECT COUNT(*) FROM $t" ) );
		}
	}
	foreach ( array( 'wpseo-premium-redirects-base' => 'Yoast Premium' ) as $opt => $label ) {
		$v = get_option( $opt );
		if ( $v ) {
			$out[] = array( 'store' => "option $opt", 'owner' => $label, 'rows' => is_array( $v ) ? count( $v ) : 1 );
		}
	}
	$n = (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$wpdb->posts} WHERE post_type = 'seopress_404'" );
	if ( $n ) {
		$out[] = array( 'store' => 'post type seopress_404', 'owner' => 'SEOPress Pro', 'rows' => $n );
	}
	return $out;
}

function wmc_settings_present() {
	$opts = array(
		'yoast'         => array( 'wpseo', 'wpseo_titles', 'wpseo_social' ),
		'rankmath'      => array( 'rank-math-options-general', 'rank-math-options-titles', 'rank-math-options-sitemap' ),
		'aioseo'        => array( 'aioseo_options' ),
		'seopress'      => array( 'seopress_titles_option_name', 'seopress_xml_sitemap_option_name' ),
		'siteseo'       => array( 'siteseo_titles_option_name' ),
		'seo-framework' => array( 'autodescription-site-settings' ),
		'slim-seo'      => array( 'slim_seo' ),
		'surerank'      => array( 'surerank_settings' ),
	);
	$out = array();
	foreach ( $opts as $s => $names ) {
		$out[ $s ] = array_values( array_filter( $names, function ( $n ) {
			return false !== get_option( $n, false );
		} ) );
	}
	return $out;
}

$args = isset( $args ) ? $args : array();
$mode = $args[0] ?? 'summary';

if ( 'summary' === $mode ) {
	$active = wmc_active();
	$suites = array();
	$opts   = wmc_settings_present();
	foreach ( array_keys( WMC_SUITES ) as $s ) {
		$posts = count( wmc_post_ids( $s, 100000 ) );
		$terms = count( wmc_term_ids( $s, 100000 ) );
		if ( ! $posts && ! $terms && ! $opts[ $s ] && ! in_array( $s, $active, true ) ) {
			continue;
		}
		$suites[ $s ] = array(
			'active'           => in_array( $s, $active, true ),
			'posts_with_data'  => $posts,
			'terms_with_data'  => $terms,
			'settings_options' => $opts[ $s ],
		);
	}
	$leftover = array_keys( array_filter( $suites, function ( $v ) {
		return ! $v['active'] && ( $v['posts_with_data'] || $v['terms_with_data'] );
	} ) );
	$notes = array();
	if ( count( $active ) > 1 ) {
		$notes[] = 'More than one SEO suite is active. Pick one owner before migrating; both are printing head tags.';
	}
	if ( ! $active && $leftover ) {
		$notes[] = 'No SEO suite is active, so the stored values below are dormant and nothing prints them.';
	}
	if ( $leftover && $active ) {
		$notes[] = 'Run compare to see which leftover values the active suite does not have.';
	}
	wmc_out( array(
		'active'          => $active,
		'suites'          => $suites,
		'leftover_from'   => $leftover,
		'redirect_stores' => wmc_redirect_stores(),
		'notes'           => $notes,
	) );
	return;
}

if ( 'compare' === $mode ) {
	$limit  = max( 1, (int) ( $args[1] ?? 200 ) );
	$which  = $args[2] ?? 'all';
	$active = wmc_active();
	if ( count( $active ) > 1 ) {
		wmc_out( array( 'error' => 'More than one SEO suite is active: ' . implode( ', ', $active ) . '. Resolve ownership first.' ), 2 );
	}
	$owner   = $active[0] ?? null;
	$sources = array_values( array_diff( array_keys( WMC_SUITES ), $active ) );
	$objects = array();
	foreach ( array( 'post', 'term' ) as $kind ) {
		if ( 'all' !== $which && $kind !== $which ) {
			continue;
		}
		foreach ( $sources as $s ) {
			$ids = 'post' === $kind ? wmc_post_ids( $s, $limit ) : wmc_term_ids( $s, $limit );
			foreach ( $ids as $id ) {
				$objects[ "$kind:$id" ] = array( $kind, $id );
			}
		}
		if ( $owner ) {
			// Values in the active suite's own storage can carry foreign variable syntax after an import.
			$ids = 'post' === $kind ? wmc_post_ids( $owner, $limit ) : wmc_term_ids( $owner, $limit );
			foreach ( $ids as $id ) {
				$objects[ "$kind:$id" ] = array( $kind, $id );
			}
		}
	}
	$objects  = array_slice( $objects, 0, $limit, true );
	$findings = array();
	$counts   = array( 'objects' => count( $objects ), 'carried' => 0, 'missing' => 0, 'differs' => 0, 'robots_lost' => 0, 'untranslated_variables' => 0 );
	foreach ( $objects as list( $kind, $id ) ) {
		if ( 'post' === $kind ) {
			$p     = get_post( $id );
			$label = $p ? $p->post_title : '';
			$url   = $p && 'publish' === $p->post_status ? get_permalink( $id ) : null;
			$type  = $p ? $p->post_type : null;
		} else {
			$t     = get_term( $id );
			$label = $t && ! is_wp_error( $t ) ? $t->name : '';
			$url   = $t && ! is_wp_error( $t ) ? get_term_link( $t ) : null;
			$url   = is_wp_error( $url ) ? null : $url;
			$type  = $t && ! is_wp_error( $t ) ? $t->taxonomy : null;
		}
		$base = array( 'kind' => $kind, 'id' => $id, 'type' => $type, 'label' => $label, 'url' => $url );
		$cur  = $owner ? wmc_read( $owner, $kind, $id ) : null;
		if ( $cur ) {
			foreach ( array( 'title', 'description', 'og_title', 'og_description' ) as $field ) {
				$hits = wmc_foreign_vars( $owner, $cur[ $field ] );
				if ( $hits ) {
					++$counts['untranslated_variables'];
					$findings[] = $base + array( 'severity' => 'high', 'code' => 'untranslated-variable', 'field' => $field, 'active_value' => $cur[ $field ], 'variables' => $hits,
						'fix' => "These variables belong to another suite and print literally under $owner. Translate them with the table in references/migration-map.md." );
				}
			}
		}
		foreach ( $sources as $s ) {
			$old = wmc_read( $s, $kind, $id );
			if ( ! $old ) {
				continue;
			}
			foreach ( WMC_FIELDS as $field ) {
				$ov = wmc_norm( $field, $old[ $field ] );
				if ( '' === $ov || ( in_array( $field, array( 'noindex', 'nofollow' ), true ) && 'false' === $ov ) ) {
					continue;
				}
				$av = $cur ? wmc_norm( $field, $cur[ $field ] ) : '';
				if ( $ov === $av ) {
					++$counts['carried'];
					continue;
				}
				$row = $base + array( 'field' => $field, 'source_suite' => $s, 'source_value' => $old[ $field ], 'active_value' => $cur ? $cur[ $field ] : null );
				if ( in_array( $field, array( 'noindex', 'nofollow' ), true ) ) {
					++$counts['robots_lost'];
					$findings[] = $row + array( 'severity' => 'noindex' === $field ? 'high' : 'medium', 'code' => "$field-not-carried",
						'fix' => $owner ? "The page was $field under $s and is not under $owner. Confirm intent, then set it with seo_meta.php set." : 'No suite is active, so the directive is not printed.' );
				} elseif ( '' === $av ) {
					++$counts['missing'];
					$hits = $owner ? wmc_foreign_vars( $owner, $old[ $field ] ) : array();
					$findings[] = $row + array( 'severity' => in_array( $field, array( 'title', 'description', 'canonical' ), true ) ? 'medium' : 'low', 'code' => 'not-migrated',
						'variables' => $hits ?: null,
						'fix' => $owner ? ( "The $owner value is empty, so a template prints instead of the stored $s value. Copy it with seo_meta.php set" . ( $hits ? ' after translating the variables.' : '.' ) ) : 'No suite is active.' );
				} else {
					++$counts['differs'];
					$findings[] = $row + array( 'severity' => 'review', 'code' => 'value-differs',
						'fix' => 'Both suites hold a value. The active value is what prints; the old one may be stale. No action unless the old one was better.' );
				}
			}
		}
	}
	$rank = array( 'high' => 0, 'medium' => 1, 'low' => 2, 'review' => 3 );
	usort( $findings, function ( $a, $b ) use ( $rank ) {
		return $rank[ $a['severity'] ] <=> $rank[ $b['severity'] ] ?: strcmp( $a['field'], $b['field'] );
	} );
	wmc_out( array(
		'active'    => $owner,
		'sources'   => $sources,
		'counts'    => $counts,
		'truncated' => count( $findings ) > 300,
		'findings'  => array_slice( $findings, 0, 300 ),
	) );
	return;
}

wmc_out( array( 'error' => "Unknown mode $mode. Use summary or compare." ), 2 );
