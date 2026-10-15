<?php
/**
 * get_seo_meta / set_seo_meta for every first-class SEO suite (references/plugins/contract.md).
 *
 *   wp eval-file seo_meta.php get post 42[,43]
 *   wp eval-file seo_meta.php get term 17
 *   wp eval-file seo_meta.php set post 42 title="New title" description="..." noindex=false     # dry run
 *   wp eval-file seo_meta.php set post 42 title="New title" apply                               # write
 *   wp --ssh=host/path eval-file - set post 42 title="..." < seo_meta.php                       # remote
 *
 * Fields: title, description, canonical, noindex, nofollow, focus_keyword,
 *         og_title, og_description, twitter_title, twitter_description (social: Yoast and SEOPress posts only).
 * noindex / nofollow accept true, false, or default (use the suite's template setting).
 * An empty value (title="") clears the field so the suite's template applies again.
 *
 * Writes only when the last argument is "apply". Prints JSON: rows, read-back, rollback command.
 * Refuses when no suite, an unknown suite, or more than one suite is active.
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file seo_meta.php ...\n" );
	exit( 1 );
}

const WSG_FIELDS = array( 'title', 'description', 'canonical', 'noindex', 'nofollow', 'focus_keyword', 'og_title', 'og_description', 'twitter_title', 'twitter_description' );
const WSG_CAP_DEFAULT = 25;
const WSG_CAP_SHOP    = 10;

function wsg_out( $data, $code = 0 ) {
	echo "-----BEGIN WP-SEO-GEO RESULT-----\n" . wp_json_encode( $data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n-----END WP-SEO-GEO RESULT-----\n";
	if ( $code ) {
		exit( $code );
	}
}

function wsg_suite() {
	$map = array(
		'yoast'         => 'WPSEO_VERSION',
		'rankmath'      => 'RANK_MATH_VERSION',
		'aioseo'        => 'AIOSEO_VERSION',
		'siteseo'       => 'SITESEO_VERSION',
		'surerank'      => 'SURERANK_VERSION',
		'seopress'      => 'SEOPRESS_VERSION',
		'seo-framework' => 'THE_SEO_FRAMEWORK_VERSION',
		'slim-seo'      => 'SLIM_SEO_VER',
	);
	$on = array();
	foreach ( $map as $a => $c ) {
		if ( defined( $c ) ) {
			$on[] = $a;
		}
	}
	return $on;
}

function wsg_tri( $v ) {
	if ( null === $v ) {
		return null;
	}
	$v = strtolower( (string) $v );
	if ( in_array( $v, array( 'true', '1', 'yes', 'on' ), true ) ) {
		return true;
	}
	if ( in_array( $v, array( 'false', '0', 'no', 'off' ), true ) ) {
		return false;
	}
	return null; // default
}

function wsg_tri_str( $v ) {
	return true === $v ? 'true' : ( false === $v ? 'false' : 'default' );
}

// ---------------------------------------------------------------------------
// Per-suite storage
// ---------------------------------------------------------------------------

/** Simple post/term meta suites: field => [meta key, kind]. */
function wsg_simple_map( $suite, $kind ) {
	$maps = array(
		'siteseo'  => array(
			'title'       => '_siteseo_titles_title',
			'description' => '_siteseo_titles_desc',
			'canonical'   => '_siteseo_robots_canonical',
			'noindex'     => '_siteseo_robots_index',
			'nofollow'    => '_siteseo_robots_follow',
		),
		'seopress' => array(
			'title'               => '_seopress_titles_title',
			'description'         => '_seopress_titles_desc',
			'canonical'           => '_seopress_robots_canonical',
			'noindex'             => '_seopress_robots_index',
			'nofollow'            => '_seopress_robots_follow',
			'focus_keyword'       => '_seopress_analysis_target_kw',
			'og_title'            => '_seopress_social_fb_title',
			'og_description'      => '_seopress_social_fb_desc',
			'twitter_title'       => '_seopress_social_twitter_title',
			'twitter_description' => '_seopress_social_twitter_desc',
		),
		'rankmath' => array(
			'title'         => 'rank_math_title',
			'description'   => 'rank_math_description',
			'canonical'     => 'rank_math_canonical_url',
			'focus_keyword' => 'rank_math_focus_keyword',
		),
		'seo-framework' => array(
			'title'       => '_genesis_title',
			'description' => '_genesis_description',
			'canonical'   => '_genesis_canonical_uri',
			'noindex'     => '_genesis_noindex',
			'nofollow'    => '_genesis_nofollow',
		),
		'yoast'    => array(
			'title'               => '_yoast_wpseo_title',
			'description'         => '_yoast_wpseo_metadesc',
			'canonical'           => '_yoast_wpseo_canonical',
			'noindex'             => '_yoast_wpseo_meta-robots-noindex',
			'nofollow'            => '_yoast_wpseo_meta-robots-nofollow',
			'focus_keyword'       => '_yoast_wpseo_focuskw',
			'og_title'            => '_yoast_wpseo_opengraph-title',
			'og_description'      => '_yoast_wpseo_opengraph-description',
			'twitter_title'       => '_yoast_wpseo_twitter-title',
			'twitter_description' => '_yoast_wpseo_twitter-description',
		),
	);
	$m = isset( $maps[ $suite ] ) ? $maps[ $suite ] : array();
	if ( 'term' === $kind ) {
		// Social and focus keys are verified on posts only; terms get the core fields.
		$m = array_intersect_key( $m, array_flip( array( 'title', 'description', 'canonical', 'noindex', 'nofollow', 'focus_keyword' ) ) );
		if ( in_array( $suite, array( 'seopress', 'siteseo' ), true ) ) {
			unset( $m['focus_keyword'] );
		}
	}
	return $m;
}

function wsg_get_meta( $kind, $id, $key ) {
	return 'term' === $kind ? get_term_meta( $id, $key, true ) : get_post_meta( $id, $key, true );
}

function wsg_set_meta( $kind, $id, $key, $value ) {
	if ( '' === $value || null === $value ) {
		return 'term' === $kind ? delete_term_meta( $id, $key ) : delete_post_meta( $id, $key );
	}
	$value = is_array( $value ) ? wp_slash( $value ) : wp_slash( (string) $value );
	return 'term' === $kind ? update_term_meta( $id, $key, $value ) : update_post_meta( $id, $key, $value );
}

function wsg_term_tax( $id ) {
	$t = get_term( $id );
	return ( $t && ! is_wp_error( $t ) ) ? $t->taxonomy : null;
}

/** Read normalized fields. Returns [fields, stores]. */
function wsg_read( $suite, $kind, $id ) {
	$f = array_fill_keys( WSG_FIELDS, null );
	$s = array();

	switch ( $suite ) {
		case 'yoast':
			if ( 'term' === $kind ) {
				$tax = wsg_term_tax( $id );
				$all = get_option( 'wpseo_taxonomy_meta', array() );
				$row = isset( $all[ $tax ][ $id ] ) ? $all[ $tax ][ $id ] : array();
				foreach ( array( 'title' => 'wpseo_title', 'description' => 'wpseo_desc', 'canonical' => 'wpseo_canonical', 'focus_keyword' => 'wpseo_focuskw' ) as $k => $key ) {
					$f[ $k ] = isset( $row[ $key ] ) ? $row[ $key ] : '';
					$s[ $k ] = "option wpseo_taxonomy_meta[$tax][$id][$key]";
				}
				$ni           = isset( $row['wpseo_noindex'] ) ? $row['wpseo_noindex'] : 'default';
				$f['noindex'] = 'noindex' === $ni ? true : ( 'index' === $ni ? false : null );
				$s['noindex'] = "option wpseo_taxonomy_meta[$tax][$id][wpseo_noindex]";
				break;
			}
			foreach ( wsg_simple_map( 'yoast', $kind ) as $k => $key ) {
				$s[ $k ] = "post meta $key";
				$v       = get_post_meta( $id, $key, true );
				if ( 'noindex' === $k ) {
					$f[ $k ] = '1' === (string) $v ? true : ( '2' === (string) $v ? false : null );
				} elseif ( 'nofollow' === $k ) {
					$f[ $k ] = '1' === (string) $v ? true : null;
				} else {
					$f[ $k ] = $v;
				}
			}
			break;

		case 'rankmath':
			foreach ( wsg_simple_map( 'rankmath', $kind ) as $k => $key ) {
				$f[ $k ] = wsg_get_meta( $kind, $id, $key );
				$s[ $k ] = "$kind meta $key";
			}
			$r            = (array) wsg_get_meta( $kind, $id, 'rank_math_robots' );
			$f['noindex'] = in_array( 'noindex', $r, true ) ? true : ( in_array( 'index', $r, true ) ? false : null );
			$f['nofollow'] = in_array( 'nofollow', $r, true ) ? true : null;
			$s['noindex']  = $s['nofollow'] = "$kind meta rank_math_robots (array)";
			break;

		case 'aioseo':
			if ( 'term' === $kind ) {
				return array( null, array( 'error' => 'AIOSEO free has no per-term SEO storage (wp_aioseo_terms is Pro).' ) );
			}
			$p = \AIOSEO\Plugin\Common\Models\Post::getPost( $id );
			foreach ( array( 'title' => 'title', 'description' => 'description', 'canonical' => 'canonical_url', 'focus_keyword' => 'focus_keyword', 'og_title' => 'og_title', 'og_description' => 'og_description', 'twitter_title' => 'twitter_title', 'twitter_description' => 'twitter_description' ) as $k => $col ) {
				$f[ $k ] = isset( $p->$col ) ? $p->$col : null;
				$s[ $k ] = "wp_aioseo_posts.$col";
			}
			$default       = ! empty( $p->robots_default ) || ! $p->exists();
			$f['noindex']  = $default ? null : (bool) $p->robots_noindex;
			$f['nofollow'] = $default ? null : (bool) $p->robots_nofollow;
			$s['noindex']  = 'wp_aioseo_posts.robots_default + robots_noindex';
			$s['nofollow'] = 'wp_aioseo_posts.robots_default + robots_nofollow';
			$f['_row_exists'] = $p->exists();
			break;

		case 'siteseo':
		case 'seopress':
			foreach ( wsg_simple_map( $suite, $kind ) as $k => $key ) {
				$v       = wsg_get_meta( $kind, $id, $key );
				$s[ $k ] = "$kind meta $key";
				$f[ $k ] = in_array( $k, array( 'noindex', 'nofollow' ), true ) ? ( 'yes' === $v ? true : null ) : $v;
			}
			break;

		case 'surerank':
			$g             = (array) wsg_get_meta( $kind, $id, 'surerank_settings_general' );
			$f['title']       = isset( $g['page_title'] ) ? $g['page_title'] : '';
			$f['description'] = isset( $g['page_description'] ) ? $g['page_description'] : '';
			$f['canonical']   = isset( $g['canonical_url'] ) ? $g['canonical_url'] : '';
			$prefix           = 'surerank_settings_post_';
			$ni               = wsg_get_meta( $kind, $id, $prefix . 'no_index' );
			$f['noindex']     = 'yes' === $ni ? true : ( 'no' === $ni ? false : null );
			$f['nofollow']    = 'yes' === wsg_get_meta( $kind, $id, $prefix . 'no_follow' ) ? true : null;
			$s = array(
				'title'       => "$kind meta surerank_settings_general[page_title]",
				'description' => "$kind meta surerank_settings_general[page_description]",
				'canonical'   => "$kind meta surerank_settings_general[canonical_url]",
				'noindex'     => "$kind meta {$prefix}no_index",
				'nofollow'    => "$kind meta {$prefix}no_follow",
			);
			break;

		case 'seo-framework':
			if ( 'term' === $kind ) {
				$m = (array) get_term_meta( $id, 'autodescription-term-settings', true );
				foreach ( array( 'title' => 'doctitle', 'description' => 'description', 'canonical' => 'canonical' ) as $k => $key ) {
					$f[ $k ] = isset( $m[ $key ] ) ? $m[ $key ] : '';
					$s[ $k ] = "term meta autodescription-term-settings[$key]";
				}
				foreach ( array( 'noindex', 'nofollow' ) as $k ) {
					$v       = isset( $m[ $k ] ) ? (int) $m[ $k ] : 0;
					$f[ $k ] = 1 === $v ? true : ( -1 === $v ? false : null );
					$s[ $k ] = "term meta autodescription-term-settings[$k]";
				}
				break;
			}
			foreach ( wsg_simple_map( 'seo-framework', $kind ) as $k => $key ) {
				$v       = get_post_meta( $id, $key, true );
				$s[ $k ] = "post meta $key";
				$f[ $k ] = in_array( $k, array( 'noindex', 'nofollow' ), true ) ? ( 1 === (int) $v ? true : ( -1 === (int) $v ? false : null ) ) : $v;
			}
			break;

		case 'slim-seo':
			$m = (array) wsg_get_meta( $kind, $id, 'slim_seo' );
			foreach ( array( 'title', 'description', 'canonical' ) as $k ) {
				$f[ $k ] = isset( $m[ $k ] ) ? $m[ $k ] : '';
				$s[ $k ] = "$kind meta slim_seo[$k]";
			}
			$f['noindex'] = ! empty( $m['noindex'] ) ? true : null;
			$s['noindex'] = "$kind meta slim_seo[noindex]";
			break;
	}
	return array( $f, $s );
}

/** Which normalized fields this suite can write for this kind. */
function wsg_writable( $suite, $kind ) {
	$core = array( 'title', 'description', 'canonical', 'noindex' );
	switch ( $suite ) {
		case 'yoast':
			return 'term' === $kind ? array_merge( $core, array( 'focus_keyword' ) ) : WSG_FIELDS;
		case 'seopress':
			return 'term' === $kind ? array_merge( $core, array( 'nofollow' ) ) : WSG_FIELDS;
		case 'rankmath':
			return array_merge( $core, array( 'nofollow', 'focus_keyword' ) );
		case 'aioseo':
			return 'term' === $kind ? array() : WSG_FIELDS;
		case 'siteseo':
		case 'surerank':
		case 'seo-framework':
			return array_merge( $core, array( 'nofollow' ) );
		case 'slim-seo':
			return $core;
	}
	return array();
}

function wsg_write( $suite, $kind, $id, $changes ) {
	switch ( $suite ) {
		case 'yoast':
			if ( 'term' === $kind ) {
				$tax = wsg_term_tax( $id );
				$all = get_option( 'wpseo_taxonomy_meta', array() );
				$row = isset( $all[ $tax ][ $id ] ) ? $all[ $tax ][ $id ] : array();
				$keys = array( 'title' => 'wpseo_title', 'description' => 'wpseo_desc', 'canonical' => 'wpseo_canonical', 'focus_keyword' => 'wpseo_focuskw' );
				foreach ( $changes as $k => $v ) {
					if ( 'noindex' === $k ) {
						$row['wpseo_noindex'] = true === $v ? 'noindex' : ( false === $v ? 'index' : 'default' );
					} elseif ( isset( $keys[ $k ] ) ) {
						$row[ $keys[ $k ] ] = $v;
					}
				}
				$all[ $tax ][ $id ] = $row;
				update_option( 'wpseo_taxonomy_meta', $all );
				wp_update_term( $id, $tax ); // fires the indexable rebuild; the option write alone is not rendered
				return;
			}
			$map = wsg_simple_map( 'yoast', $kind );
			foreach ( $changes as $k => $v ) {
				if ( 'noindex' === $k ) {
					$v = true === $v ? '1' : ( false === $v ? '2' : '0' );
				} elseif ( 'nofollow' === $k ) {
					$v = true === $v ? '1' : '0';
				}
				wsg_set_meta( $kind, $id, $map[ $k ], $v );
			}
			return;

		case 'rankmath':
			$map = wsg_simple_map( 'rankmath', $kind );
			foreach ( $changes as $k => $v ) {
				if ( isset( $map[ $k ] ) ) {
					wsg_set_meta( $kind, $id, $map[ $k ], $v );
				}
			}
			if ( array_key_exists( 'noindex', $changes ) || array_key_exists( 'nofollow', $changes ) ) {
				$r = array_values( array_diff( (array) wsg_get_meta( $kind, $id, 'rank_math_robots' ), array( '' ) ) );
				if ( array_key_exists( 'noindex', $changes ) ) {
					$r = array_values( array_diff( $r, array( 'index', 'noindex' ) ) );
					if ( null !== $changes['noindex'] ) {
						array_unshift( $r, $changes['noindex'] ? 'noindex' : 'index' );
					}
				}
				if ( array_key_exists( 'nofollow', $changes ) ) {
					$r = array_values( array_diff( $r, array( 'nofollow' ) ) );
					if ( true === $changes['nofollow'] ) {
						$r[] = 'nofollow';
					}
				}
				wsg_set_meta( $kind, $id, 'rank_math_robots', $r ? $r : '' );
				if ( class_exists( '\RankMath\Sitemap\Cache' ) ) {
					\RankMath\Sitemap\Cache::invalidate_storage();
				}
			}
			return;

		case 'aioseo':
			$p    = \AIOSEO\Plugin\Common\Models\Post::getPost( $id );
			$cols = array( 'title' => 'title', 'description' => 'description', 'canonical' => 'canonical_url', 'focus_keyword' => 'focus_keyword', 'og_title' => 'og_title', 'og_description' => 'og_description', 'twitter_title' => 'twitter_title', 'twitter_description' => 'twitter_description' );
			if ( ! $p->exists() ) {
				$p->post_id = $id;
			}
			foreach ( $changes as $k => $v ) {
				if ( isset( $cols[ $k ] ) ) {
					$p->{$cols[ $k ]} = '' === $v ? null : $v;
				}
			}
			if ( array_key_exists( 'noindex', $changes ) || array_key_exists( 'nofollow', $changes ) ) {
				$ni = array_key_exists( 'noindex', $changes ) ? $changes['noindex'] : ( $p->robots_default ? null : (bool) $p->robots_noindex );
				$nf = array_key_exists( 'nofollow', $changes ) ? $changes['nofollow'] : ( $p->robots_default ? null : (bool) $p->robots_nofollow );
				$p->robots_default  = ( null === $ni && null === $nf ) ? 1 : 0;
				$p->robots_noindex  = $ni ? 1 : 0;
				$p->robots_nofollow = $nf ? 1 : 0;
			}
			$p->save();
			return;

		case 'siteseo':
		case 'seopress':
			$map = wsg_simple_map( $suite, $kind );
			foreach ( $changes as $k => $v ) {
				if ( in_array( $k, array( 'noindex', 'nofollow' ), true ) ) {
					$v = true === $v ? 'yes' : '';
				}
				wsg_set_meta( $kind, $id, $map[ $k ], $v );
			}
			return;

		case 'surerank':
			$data = array();
			$keys = array( 'title' => 'page_title', 'description' => 'page_description', 'canonical' => 'canonical_url' );
			foreach ( $changes as $k => $v ) {
				if ( isset( $keys[ $k ] ) ) {
					$data[ $keys[ $k ] ] = $v;
				} elseif ( 'noindex' === $k ) {
					$data['post_no_index'] = true === $v ? 'yes' : 'no';
				} elseif ( 'nofollow' === $k ) {
					$data['post_no_follow'] = true === $v ? 'yes' : 'no';
				}
			}
			if ( 'term' === $kind ) {
				\SureRank\Inc\API\Term::update_term_meta_common( $id, $data );
			} else {
				\SureRank\Inc\API\Post::update_post_meta_common( $id, $data );
			}
			// The API backfills an empty value with the global template; drop it so the template stays live.
			$g = wsg_get_meta( $kind, $id, 'surerank_settings_general' );
			if ( is_array( $g ) ) {
				foreach ( $changes as $k => $v ) {
					if ( '' === $v && isset( $keys[ $k ] ) ) {
						unset( $g[ $keys[ $k ] ] );
					}
				}
				wsg_set_meta( $kind, $id, 'surerank_settings_general', $g ? $g : '' );
			}
			return;

		case 'seo-framework':
			$qubit = function ( $v ) {
				return true === $v ? 1 : ( false === $v ? -1 : 0 );
			};
			if ( 'term' === $kind ) {
				$m    = (array) get_term_meta( $id, 'autodescription-term-settings', true );
				$keys = array( 'title' => 'doctitle', 'description' => 'description', 'canonical' => 'canonical' );
				foreach ( $changes as $k => $v ) {
					if ( isset( $keys[ $k ] ) ) {
						$m[ $keys[ $k ] ] = $v;
					} else {
						$m[ $k ] = $qubit( $v );
					}
				}
				update_term_meta( $id, 'autodescription-term-settings', wp_slash( $m ) );
				return;
			}
			$map = wsg_simple_map( 'seo-framework', $kind );
			foreach ( $changes as $k => $v ) {
				if ( in_array( $k, array( 'noindex', 'nofollow' ), true ) ) {
					$v = $qubit( $v );
					$v = 0 === $v ? '' : $v;
				}
				wsg_set_meta( $kind, $id, $map[ $k ], $v );
			}
			return;

		case 'slim-seo':
			$m = (array) wsg_get_meta( $kind, $id, 'slim_seo' );
			foreach ( $changes as $k => $v ) {
				if ( 'noindex' === $k ) {
					if ( true === $v ) {
						$m['noindex'] = 1;
					} else {
						unset( $m['noindex'] );
					}
				} elseif ( '' === $v ) {
					unset( $m[ $k ] );
				} else {
					$m[ $k ] = $v;
				}
			}
			wsg_set_meta( $kind, $id, 'slim_seo', $m ? $m : '' );
			return;
	}
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

$argv_ = isset( $args ) ? array_values( (array) $args ) : array();
$op    = isset( $argv_[0] ) ? $argv_[0] : '';
$kind  = isset( $argv_[1] ) ? $argv_[1] : '';
$ids   = isset( $argv_[2] ) ? array_filter( array_map( 'intval', explode( ',', $argv_[2] ) ) ) : array();
$rest  = array_slice( $argv_, 3 );
$apply = in_array( 'apply', $rest, true );

if ( ! in_array( $op, array( 'get', 'set' ), true ) || ! in_array( $kind, array( 'post', 'term' ), true ) || ! $ids ) {
	wsg_out( array( 'error' => 'usage: get|set post|term <id[,id...]> [field=value ...] [apply]' ), 1 );
}

$suites = wsg_suite();
if ( count( $suites ) !== 1 ) {
	wsg_out( array( 'error' => $suites ? 'More than one SEO suite is active: ' . implode( ', ', $suites ) . '. Writes and adapter reads are blocked; see multiple-seo-suites in references/shared/fingerprint.md.' : 'No first-class SEO suite is active. Read rendered output instead (references/plugins/generic.md).' ), 2 );
}
$suite = $suites[0];

$warnings = array();
if ( 'yoast' === $suite && function_exists( 'YoastSEO' ) ) {
	$helper = YoastSEO()->helpers->indexable;
	if ( ! $helper->should_index_indexables() ) {
		$warnings[] = 'Yoast is not saving indexables on this environment (WP_ENVIRONMENT_TYPE is not production). Meta writes are stored, but pages that already have an indexable row keep rendering the old values until the site runs in production. Verify rendered output before reporting success.';
	}
}

foreach ( $ids as $id ) {
	$exists = 'term' === $kind ? (bool) get_term( $id ) : (bool) get_post( $id );
	if ( ! $exists ) {
		wsg_out( array( 'error' => "$kind $id does not exist" ), 1 );
	}
}

if ( 'get' === $op ) {
	$rows = array();
	foreach ( $ids as $id ) {
		list( $f, $s ) = wsg_read( $suite, $kind, $id );
		$rows[]        = array( 'target' => "$kind $id", 'type' => 'term' === $kind ? wsg_term_tax( $id ) : get_post_type( $id ), 'fields' => $f, 'stores' => $s );
	}
	wsg_out( array( 'suite' => $suite, 'warnings' => $warnings, 'rows' => $rows ) );
	return;
}

// set
$changes = array();
foreach ( $rest as $pair ) {
	if ( 'apply' === $pair ) {
		continue;
	}
	$eq = strpos( $pair, '=' );
	if ( false === $eq ) {
		wsg_out( array( 'error' => "bad argument '$pair' (expected field=value)" ), 1 );
	}
	$k = substr( $pair, 0, $eq );
	$v = substr( $pair, $eq + 1 );
	if ( ! in_array( $k, WSG_FIELDS, true ) ) {
		wsg_out( array( 'error' => "unknown field '$k'. Fields: " . implode( ', ', WSG_FIELDS ) ), 1 );
	}
	$changes[ $k ] = in_array( $k, array( 'noindex', 'nofollow' ), true ) ? wsg_tri( $v ) : $v;
}
if ( ! $changes ) {
	wsg_out( array( 'error' => 'nothing to set' ), 1 );
}
$writable = wsg_writable( $suite, $kind );
$refused  = array_diff( array_keys( $changes ), $writable );
if ( $refused ) {
	wsg_out( array( 'error' => "$suite cannot store " . implode( ', ', $refused ) . " on a $kind through this path. Writable: " . ( $writable ? implode( ', ', $writable ) : 'none' ) . '.' ), 1 );
}

$shop = false;
foreach ( $ids as $id ) {
	$type = 'term' === $kind ? wsg_term_tax( $id ) : get_post_type( $id );
	if ( in_array( $type, array( 'product', 'product_variation', 'product_cat', 'product_tag' ), true ) ) {
		$shop = true;
	}
	if ( 'product_variation' === $type ) {
		wsg_out( array( 'error' => "post $id is a product variation; variations canonicalize to the parent and are never retitled" ), 1 );
	}
}
$cap = $shop ? WSG_CAP_SHOP : WSG_CAP_DEFAULT;
if ( count( $ids ) > $cap ) {
	wsg_out( array( 'error' => count( $ids ) . " targets exceeds the batch cap of $cap" . ( $shop ? ' for products and product categories' : '' ) . '. Split the batch.' ), 1 );
}

$rows     = array();
$rollback = array();
$before   = array();
foreach ( $ids as $id ) {
	list( $f, $s ) = wsg_read( $suite, $kind, $id );
	$before[ $id ] = $f;
	$undo          = array();
	foreach ( $changes as $k => $v ) {
		$old    = $f[ $k ];
		$rows[] = array(
			'target' => "$kind $id",
			'field'  => $k,
			'store'  => isset( $s[ $k ] ) ? $s[ $k ] : null,
			'before' => in_array( $k, array( 'noindex', 'nofollow' ), true ) ? wsg_tri_str( $old ) : (string) $old,
			'after'  => in_array( $k, array( 'noindex', 'nofollow' ), true ) ? wsg_tri_str( $v ) : (string) $v,
		);
		$undo[] = $k . '=' . escapeshellarg( in_array( $k, array( 'noindex', 'nofollow' ), true ) ? wsg_tri_str( $old ) : (string) $old );
	}
	$rollback[] = "wp eval-file seo_meta.php set $kind $id " . implode( ' ', $undo ) . ' apply';
}

if ( ! $apply ) {
	wsg_out( array( 'suite' => $suite, 'mode' => 'dry-run', 'warnings' => $warnings, 'rows' => $rows, 'note' => 'Nothing written. Re-run with "apply" after approval.' ) );
	return;
}

$results = array();
foreach ( $ids as $id ) {
	wsg_write( $suite, $kind, $id, $changes );
	if ( 'post' === $kind ) {
		clean_post_cache( $id );
	} else {
		clean_term_cache( $id );
	}
	list( $after ) = wsg_read( $suite, $kind, $id );
	foreach ( $changes as $k => $v ) {
		$got       = $after[ $k ];
		$want      = $v;
		// Robots: verify the effective directive. Several suites cannot store a forced "index", so false and default read back alike.
		$ok        = in_array( $k, array( 'noindex', 'nofollow' ), true ) ? ( ( true === $got ) === ( true === $want ) ) : ( (string) $got === (string) $want );
		$results[] = array( 'target' => "$kind $id", 'field' => $k, 'stored' => $ok ? 'verified' : 'mismatch', 'value' => in_array( $k, array( 'noindex', 'nofollow' ), true ) ? wsg_tri_str( $got ) : (string) $got );
		if ( ! $ok ) {
			wsg_out( array( 'suite' => $suite, 'mode' => 'applied', 'stopped' => "read-back mismatch on $kind $id $k", 'readback' => $results, 'rollback' => $rollback ), 3 );
		}
	}
}
wsg_out(
	array(
		'suite'    => $suite,
		'mode'     => 'applied',
		'warnings' => $warnings,
		'rows'     => $rows,
		'readback' => $results,
		'next'     => 'Re-fetch the URL to confirm the rendered output (scripts/fetch.py). Clear page caches if a cache plugin is active.',
		'rollback' => $rollback,
		'before'   => $before,
	)
);
