<?php
/**
 * wp-seo-geo-skills fingerprint (read-only).
 *
 *   wp eval-file detect.php                   # full fingerprint, fetches a few public URLs
 *   wp eval-file detect.php no-http           # skip loopback HTTP checks (or DETECT_NO_HTTP=1)
 *   wp --ssh=user@host/path eval-file - < detect.php   # remote: the script is read from stdin
 *   python3 fingerprint.py --wp "wp --path=/srv/site"   # runs this, extracts and saves the JSON
 *
 * Output: one JSON object between BEGIN/END marker lines, see references/shared/fingerprint.md.
 * This script never writes to the database or the filesystem.
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file detect.php\n" );
	exit( 1 );
}

require_once ABSPATH . 'wp-admin/includes/plugin.php';

$wsg_http = ! getenv( 'DETECT_NO_HTTP' ) && ! ( isset( $args ) && in_array( 'no-http', (array) $args, true ) );

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function wsg_active_plugins() {
	$active = (array) get_option( 'active_plugins', array() );
	if ( is_multisite() ) {
		$active = array_merge( $active, array_keys( (array) get_site_option( 'active_sitewide_plugins', array() ) ) );
	}
	return array_values( array_unique( $active ) );
}

function wsg_plugin_version( $basename ) {
	static $all = null;
	if ( null === $all ) {
		$all = get_plugins();
	}
	return isset( $all[ $basename ]['Version'] ) ? $all[ $basename ]['Version'] : null;
}

function wsg_plugin_name( $basename ) {
	$all = get_plugins();
	return isset( $all[ $basename ]['Name'] ) ? $all[ $basename ]['Name'] : $basename;
}

/** Active plugins whose folder slug is in $slugs. */
function wsg_match_slugs( $active, $slugs ) {
	$out = array();
	foreach ( $active as $basename ) {
		$slug = strtok( $basename, '/' );
		if ( in_array( $slug, $slugs, true ) ) {
			$out[] = $basename;
		}
	}
	return $out;
}

function wsg_fetch( $url, $redirects = 3 ) {
	$r = wp_remote_get(
		$url,
		array(
			'timeout'     => 15,
			'redirection' => $redirects,
			'sslverify'   => false,
			'user-agent'  => 'wp-seo-geo-skills/detect',
		)
	);
	if ( is_wp_error( $r ) ) {
		return array( 'status' => null, 'error' => $r->get_error_message(), 'body' => '' );
	}
	return array(
		'status'   => wp_remote_retrieve_response_code( $r ),
		'location' => wp_remote_retrieve_header( $r, 'location' ),
		'body'     => wp_remote_retrieve_body( $r ),
	);
}

function wsg_collect_types( $node, &$types ) {
	if ( ! is_array( $node ) ) {
		return;
	}
	if ( isset( $node['@type'] ) ) {
		foreach ( (array) $node['@type'] as $t ) {
			if ( is_string( $t ) ) {
				$types[ $t ] = true;
			}
		}
	}
	foreach ( $node as $v ) {
		if ( is_array( $v ) ) {
			wsg_collect_types( $v, $types );
		}
	}
}

/** JSON-LD blocks with the emitter inferred from the script tag marker. */
function wsg_jsonld( $html ) {
	$markers = array(
		'class:yoast-schema-graph' => 'yoast',
		'class:rank-math-schema'   => 'rankmath',
		'class:aioseo-schema'      => 'aioseo',
		'id:surerank-schema'       => 'surerank',
		'id:slim-seo-schema'       => 'slim-seo',
		'id:website-schema'        => 'seopress',
	);
	$blocks = array();
	if ( ! preg_match_all( '#<script\b([^>]*)>(.*?)</script>#is', $html, $m, PREG_SET_ORDER ) ) {
		return $blocks;
	}
	foreach ( $m as $s ) {
		if ( ! preg_match( '#type=["\']application/ld\+json["\']#i', $s[1] ) ) {
			continue;
		}
		$emitter = 'plain';
		$before  = substr( $html, 0, strpos( $html, $s[0] ) );
		$open    = strrpos( $before, '<!-- The SEO Framework by' );
		if ( false !== $open && false === strpos( substr( $before, $open ), '<!-- / The SEO Framework' ) ) {
			$emitter = 'seo-framework';
		}
		foreach ( $markers as $marker => $who ) {
			list( $attr, $val ) = explode( ':', $marker, 2 );
			if ( preg_match( '#\b' . $attr . '=["\'][^"\']*\b' . preg_quote( $val, '#' ) . '\b#i', $s[1] ) ) {
				$emitter = $who;
				break;
			}
		}
		$types = array();
		wsg_collect_types( json_decode( trim( $s[2] ), true ), $types );
		$blocks[] = array( 'emitter' => $emitter, 'types' => array_keys( $types ) );
	}
	return $blocks;
}

function wsg_render_summary( $url ) {
	$r = wsg_fetch( $url );
	if ( empty( $r['body'] ) ) {
		return array( 'url' => $url, 'status' => $r['status'], 'error' => isset( $r['error'] ) ? $r['error'] : 'empty body' );
	}
	preg_match_all( '#itemtype=["\']https?://schema\.org/([A-Za-z]+)#i', $r['body'], $md );
	preg_match_all( '#<h1\b[^>]*>(.*?)</h1>#is', $r['body'], $h1 );
	return array(
		'url'       => $url,
		'status'    => $r['status'],
		'jsonld'    => wsg_jsonld( $r['body'] ),
		'microdata' => array_values( array_unique( $md[1] ) ),
		'h1'        => array_map( function ( $h ) { return trim( wp_strip_all_tags( $h ) ); }, $h1[1] ),
	);
}

// ---------------------------------------------------------------------------
// Site
// ---------------------------------------------------------------------------

$home   = home_url( '/' );
$host   = wp_parse_url( $home, PHP_URL_HOST );
$env    = function_exists( 'wp_get_environment_type' ) ? wp_get_environment_type() : 'production';
$local  = (bool) preg_match( '/(^localhost$|^127\.|^10\.|^192\.168\.|\.local$|\.test$|\.localhost$|\.ddev\.site$|\.lndo\.site$)/', (string) $host );
if ( 'production' === $env && $local ) {
	$env = 'local';
}

$fp = array(
	'schema_version' => 1,
	'generated_at'   => gmdate( 'c' ),
	'source'         => 'wp-cli',
	'site'           => array(
		'home'        => $home,
		'environment' => $env,
		'wp_version'  => get_bloginfo( 'version' ),
		'php_version' => PHP_VERSION,
		'multisite'   => is_multisite(),
		'blog_public' => (bool) get_option( 'blog_public' ),
		'permalinks'  => (string) get_option( 'permalink_structure' ),
	),
	'conflicts'      => array(),
	'unknown'        => array(),
);
$active  = wsg_active_plugins();
$add     = function ( $code, $severity, $blocks, $detail ) use ( &$fp ) {
	$fp['conflicts'][] = array( 'code' => $code, 'severity' => $severity, 'blocks' => $blocks, 'detail' => $detail );
};
$nonlive = in_array( $env, array( 'local', 'development', 'staging' ), true );

if ( ! $fp['site']['blog_public'] && ! $nonlive ) {
	$add( 'search-engines-discouraged', 'critical', array(), 'Settings > Reading "Discourage search engines" is on (blog_public = 0).' );
}

// ---------------------------------------------------------------------------
// SEO suite
// ---------------------------------------------------------------------------

$suites = array(
	'yoast'         => array( 'const' => 'WPSEO_VERSION', 'slugs' => array( 'wordpress-seo' ), 'name' => 'Yoast SEO', 'pro' => array( 'wordpress-seo-premium', 'wpseo-woocommerce', 'wpseo-local', 'wpseo-news', 'wpseo-video' ) ),
	'rankmath'      => array( 'const' => 'RANK_MATH_VERSION', 'slugs' => array( 'seo-by-rank-math' ), 'name' => 'Rank Math', 'pro' => array( 'seo-by-rank-math-pro' ) ),
	'aioseo'        => array( 'const' => 'AIOSEO_VERSION', 'slugs' => array( 'all-in-one-seo-pack', 'all-in-one-seo-pack-pro' ), 'name' => 'All in One SEO', 'pro' => array( 'all-in-one-seo-pack-pro', 'aioseo-redirects', 'aioseo-local-business', 'aioseo-video-sitemap', 'aioseo-news-sitemap', 'aioseo-image-seo', 'aioseo-index-now', 'aioseo-rest-api', 'aioseo-link-assistant', 'aioseo-eeat' ) ),
	'siteseo'       => array( 'const' => 'SITESEO_VERSION', 'slugs' => array( 'siteseo' ), 'name' => 'SiteSEO', 'pro' => array( 'siteseo-pro' ) ),
	'surerank'      => array( 'const' => 'SURERANK_VERSION', 'slugs' => array( 'surerank' ), 'name' => 'SureRank', 'pro' => array( 'surerank-pro' ) ),
	'seopress'      => array( 'const' => 'SEOPRESS_VERSION', 'slugs' => array( 'wp-seopress' ), 'name' => 'SEOPress', 'pro' => array( 'wp-seopress-pro' ) ),
	'seo-framework' => array( 'const' => 'THE_SEO_FRAMEWORK_VERSION', 'slugs' => array( 'autodescription' ), 'name' => 'The SEO Framework', 'pro' => array( 'the-seo-framework-extension-manager' ) ),
	'slim-seo'      => array( 'const' => 'SLIM_SEO_VER', 'slugs' => array( 'slim-seo' ), 'name' => 'Slim SEO', 'pro' => array( 'slim-seo-pro' ) ),
);
// SEO suites without an adapter. Cache plugins, link checkers, and analyzers are deliberately absent.
$generic_suites = array( 'squirrly-seo', 'smartcrawl-seo', 'wpmu-dev-seo', 'seo-simple-pack', 'wp-meta-seo', 'premium-seo-pack', 'seo-ultimate', 'platinum-seo-pack', 'seo-by-10web', 'seo-wordpress', 'wp-seo-structured-data-schema', 'rank-optimizer-pro' );

$found = array();
foreach ( $suites as $adapter => $s ) {
	$hits = wsg_match_slugs( $active, $s['slugs'] );
	if ( $hits || defined( $s['const'] ) ) {
		$basename = $hits ? $hits[0] : null;
		$found[]  = array(
			'adapter' => $adapter,
			'plugin'  => $basename,
			'name'    => $s['name'],
			'version' => defined( $s['const'] ) ? constant( $s['const'] ) : ( $basename ? wsg_plugin_version( $basename ) : null ),
			'pro'     => array_map(
				function ( $b ) {
					return array( 'plugin' => $b, 'version' => wsg_plugin_version( $b ) );
				},
				wsg_match_slugs( $active, $s['pro'] )
			),
		);
	}
}
foreach ( wsg_match_slugs( $active, $generic_suites ) as $b ) {
	$found[] = array( 'adapter' => 'generic', 'plugin' => $b, 'name' => wsg_plugin_name( $b ), 'version' => wsg_plugin_version( $b ), 'pro' => array() );
}

$seo = array( 'adapter' => 'none', 'plugin' => null, 'name' => null, 'version' => null, 'state' => null, 'pro' => array(), 'others' => array() );
if ( $found ) {
	$primary = $found[0];
	$seo     = array_merge( $seo, $primary, array( 'state' => 'active' ) );
	$seo['others'] = array_map(
		function ( $f ) {
			return array( 'adapter' => $f['adapter'], 'plugin' => $f['plugin'], 'name' => $f['name'], 'version' => $f['version'] );
		},
		array_slice( $found, 1 )
	);
	if ( $seo['others'] ) {
		$add( 'multiple-seo-suites', 'critical', array( 'seo-writes', 'schema-writes' ), implode( ', ', wp_list_pluck( $found, 'name' ) ) . ' are active at the same time.' );
	}
	if ( 'generic' === $seo['adapter'] ) {
		$add( 'unknown-seo-suite', 'high', array( 'seo-writes', 'schema-writes' ), $seo['name'] . ' has no adapter; read rendered output only.' );
	}
	if ( 'rankmath' === $seo['adapter'] && class_exists( '\RankMath\Helper' ) && method_exists( '\RankMath\Helper', 'is_invalid_registration' ) && \RankMath\Helper::is_invalid_registration() ) {
		$seo['state'] = 'not-configured';
		$add( 'seo-suite-not-configured', 'high', array( 'seo-writes' ), 'Rank Math is active but the setup wizard was not completed or skipped, so it prints no frontend output.' );
	}
	if ( 'yoast' === $seo['adapter'] && function_exists( 'YoastSEO' ) ) {
		try {
			if ( ! YoastSEO()->helpers->indexable->should_index_indexables() ) {
				$add( 'yoast-indexables-off', 'medium', array(), 'Yoast does not save indexables on this ' . $env . ' environment. SEO meta writes are stored but pages with an existing indexable keep rendering old values; verify rendered output after every write.' );
			}
		} catch ( \Throwable $e ) {
			$fp['unknown'][] = 'yoast indexable state';
		}
	}
}

// Sitemap.
$sitemap_urls = array(
	'yoast'         => '/sitemap_index.xml',
	'rankmath'      => '/sitemap_index.xml',
	'aioseo'        => '/sitemap.xml',
	'siteseo'       => '/sitemaps.xml',
	'surerank'      => '/sitemap_index.xml',
	'seopress'      => '/sitemaps.xml',
	'seo-framework' => '/sitemap.xml',
	'slim-seo'      => '/sitemap.xml',
);
$core_enabled = function_exists( 'wp_sitemaps_get_server' ) ? (bool) apply_filters( 'wp_sitemaps_enabled', (bool) get_option( 'blog_public' ) ) : false;
$sitemap      = array( 'owner' => null, 'url' => null, 'status' => null, 'core_enabled' => $core_enabled );
if ( isset( $sitemap_urls[ $seo['adapter'] ] ) ) {
	$sitemap['owner'] = $seo['adapter'];
	$sitemap['url']   = $sitemap_urls[ $seo['adapter'] ];
}
if ( $wsg_http ) {
	if ( $sitemap['url'] ) {
		$r                 = wsg_fetch( home_url( $sitemap['url'] ), 0 );
		$sitemap['status'] = $r['status'];
	}
	if ( ! $sitemap['url'] || 200 !== $sitemap['status'] ) {
		$r = wsg_fetch( home_url( '/wp-sitemap.xml' ), 0 );
		if ( 200 === $r['status'] ) {
			$sitemap = array_merge( $sitemap, array( 'owner' => 'core', 'url' => '/wp-sitemap.xml', 'status' => 200 ) );
		} elseif ( ! $sitemap['url'] ) {
			$sitemap = array_merge( $sitemap, array( 'owner' => 'none', 'status' => $r['status'] ) );
		}
	}
} elseif ( ! $sitemap['url'] ) {
	$sitemap = array_merge( $sitemap, array( 'owner' => $core_enabled ? 'core' : 'none', 'url' => $core_enabled ? '/wp-sitemap.xml' : null ) );
}
$seo['sitemap'] = $sitemap;

// robots.txt and llms.txt.
$seo['robots_txt'] = array( 'physical' => file_exists( ABSPATH . 'robots.txt' ) );
$seo['llms_txt']   = array( 'physical' => file_exists( ABSPATH . 'llms.txt' ), 'status' => null );
if ( $wsg_http ) {
	$r                           = wsg_fetch( home_url( '/llms.txt' ), 0 );
	$seo['llms_txt']['status']   = $r['status'];
}
if ( $seo['robots_txt']['physical'] && in_array( $seo['adapter'], array( 'rankmath', 'aioseo', 'surerank', 'slim-seo' ), true ) ) {
	$add( 'physical-robots-txt', 'medium', array( 'robots-writes' ), 'A physical robots.txt exists; the ' . $seo['name'] . ' robots.txt editor has no effect while it is there.' );
}

// Redirects.
$redirect_plugins = wsg_match_slugs( $active, array( 'redirection', 'safe-redirect-manager', '301-redirects', 'simple-301-redirects', 'eps-301-redirects', 'quick-pagepost-redirect-plugin' ) );
$suite_redirects  = null;
if ( 'rankmath' === $seo['adapter'] && class_exists( '\RankMath\Helper' ) && \RankMath\Helper::is_module_active( 'redirections' ) ) {
	$suite_redirects = 'rankmath';
} elseif ( 'yoast' === $seo['adapter'] && wsg_match_slugs( $active, array( 'wordpress-seo-premium' ) ) ) {
	$suite_redirects = 'yoast';
} elseif ( 'aioseo' === $seo['adapter'] && wsg_match_slugs( $active, array( 'aioseo-redirects' ) ) ) {
	$suite_redirects = 'aioseo';
} elseif ( 'slim-seo' === $seo['adapter'] ) {
	$ss = (array) get_option( 'slim_seo', array() );
	if ( isset( $ss['features'] ) && in_array( 'redirection', (array) $ss['features'], true ) ) {
		$suite_redirects = 'slim-seo';
	}
}
$seo['redirects'] = array(
	'owner'      => $redirect_plugins ? strtok( $redirect_plugins[0], '/' ) : ( $suite_redirects ? $suite_redirects : 'none' ),
	'suite'      => $suite_redirects,
	'standalone' => $redirect_plugins,
);
if ( $redirect_plugins && $suite_redirects ) {
	$add( 'multiple-redirect-owners', 'medium', array( 'redirect-writes' ), 'Both ' . $suite_redirects . ' redirects and ' . implode( ', ', $redirect_plugins ) . ' are active.' );
}

$fp['seo'] = $seo;

// ---------------------------------------------------------------------------
// WooCommerce
// ---------------------------------------------------------------------------

$woo = array( 'active' => class_exists( 'WooCommerce' ) );
if ( $woo['active'] ) {
	$woo['version']     = defined( 'WC_VERSION' ) ? WC_VERSION : null;
	$woo['coming_soon'] = 'yes' === get_option( 'woocommerce_coming_soon' );
	$woo['coming_soon_store_only'] = 'yes' === get_option( 'woocommerce_store_pages_only' );
	$woo['pages']       = array(
		'shop'      => (int) wc_get_page_id( 'shop' ),
		'cart'      => (int) wc_get_page_id( 'cart' ),
		'checkout'  => (int) wc_get_page_id( 'checkout' ),
		'myaccount' => (int) wc_get_page_id( 'myaccount' ),
	);
	$counts               = wp_count_posts( 'product' );
	$woo['product_count'] = isset( $counts->publish ) ? (int) $counts->publish : 0;
	$woo['addons']        = wsg_match_slugs( $active, array( 'wpseo-woocommerce', 'woocommerce-subscriptions', 'woocommerce-bookings', 'woocommerce-product-bundles', 'woocommerce-composite-products', 'woocommerce-brands' ) );

	if ( $woo['coming_soon'] && ! $nonlive ) {
		$add( 'woocommerce-coming-soon', 'critical', array(), 'WooCommerce "Coming soon" mode is on' . ( $woo['coming_soon_store_only'] ? ' for store pages' : '' ) . '; visitors and crawlers get a placeholder.' );
	}

	// Rule table: see references/plugins/woocommerce.md and verification-matrix.md section 10.
	$has_pro = ! empty( $seo['pro'] );
	switch ( $seo['adapter'] ) {
		case 'rankmath':
			$rule = ( class_exists( '\RankMath\Helper' ) && \RankMath\Helper::is_module_active( 'woocommerce' ) ) ? 'rankmath' : 'woocommerce';
			break;
		case 'yoast':
			$rule = wsg_match_slugs( $active, array( 'wpseo-woocommerce' ) ) ? 'yoast' : 'woocommerce';
			break;
		case 'surerank':
			$rule = $has_pro ? 'unknown' : 'none';
			break;
		case 'aioseo':
		case 'siteseo':
		case 'seopress':
			$rule = $has_pro ? 'unknown' : 'woocommerce';
			break;
		case 'generic':
			$rule = 'unknown';
			break;
		default:
			$rule = 'woocommerce';
	}
	$woo['product_schema_owner']    = $rule;
	$woo['product_schema_evidence'] = 'rule';
	$woo['product_schema_blocks']   = null;

	if ( $wsg_http && $woo['product_count'] && ! ( $woo['coming_soon'] ) ) {
		$ids = wc_get_products( array( 'status' => 'publish', 'visibility' => 'visible', 'limit' => 1, 'return' => 'ids', 'orderby' => 'date', 'order' => 'DESC' ) );
		if ( $ids ) {
			$render  = wsg_render_summary( get_permalink( $ids[0] ) );
			$owners  = array();
			$blocks  = 0;
			foreach ( isset( $render['jsonld'] ) ? $render['jsonld'] : array() as $b ) {
				if ( in_array( 'Product', $b['types'], true ) || in_array( 'ProductGroup', $b['types'], true ) ) {
					$blocks++;
					$owners[] = 'plain' === $b['emitter'] ? 'woocommerce' : $b['emitter'];
				}
			}
			$micro_product = isset( $render['microdata'] ) && in_array( 'Product', $render['microdata'], true );
			if ( isset( $render['jsonld'] ) ) {
				$woo['product_schema_evidence'] = 'rendered';
				$woo['product_schema_blocks']   = $blocks;
				$woo['product_schema_url']      = $render['url'];
				$woo['product_schema_owner']    = $owners ? $owners[0] : 'none';
				if ( $blocks > 1 || ( $blocks && $micro_product ) ) {
					$add( 'multiple-product-schema', 'high', array( 'schema-writes' ), 'Product markup from: ' . implode( ', ', array_unique( array_merge( $owners, $micro_product ? array( 'theme microdata' ) : array() ) ) ) . '.' );
				}
				if ( 0 === $blocks ) {
					$add( 'no-product-schema', 'medium', array(), 'No Product JSON-LD on ' . $render['url'] . '.' );
				}
			}
		}
	} elseif ( 'none' === $rule ) {
		$add( 'no-product-schema', 'medium', array(), $seo['name'] . ' (free) removes WooCommerce Product schema and emits none (rule, not rendered).' );
	}
}
$fp['woocommerce'] = $woo;

// ---------------------------------------------------------------------------
// Builders
// ---------------------------------------------------------------------------

$theme    = wp_get_theme();
$template = get_template();
$builders = array( 'active' => array(), 'versions' => array(), 'other' => array(), 'seo_output' => array( 'bricks' => null, 'divi' => null ) );

if ( defined( 'ELEMENTOR_VERSION' ) ) {
	$builders['active'][]                 = 'elementor';
	$builders['versions']['elementor']     = ELEMENTOR_VERSION;
	$builders['versions']['elementor-pro'] = defined( 'ELEMENTOR_PRO_VERSION' ) ? ELEMENTOR_PRO_VERSION : null;
}
if ( 'bricks' === $template || defined( 'BRICKS_VERSION' ) ) {
	$builders['active'][]           = 'bricks';
	$builders['versions']['bricks'] = defined( 'BRICKS_VERSION' ) ? BRICKS_VERSION : wp_get_theme( 'bricks' )->get( 'Version' );
	$bgs                            = (array) get_option( 'bricks_global_settings', array() );
	$builders['seo_output']['bricks'] = array(
		'filter_disable_seo' => (bool) apply_filters( 'bricks/frontend/disable_seo', false ),
		'settings_keys'      => array_values( array_filter( array_keys( $bgs ), function ( $k ) { return (bool) preg_match( '/seo|opengraph/i', $k ); } ) ),
		'evidence'           => 'docs-only',
	);
}
$divi_version = defined( 'ET_BUILDER_PRODUCT_VERSION' ) ? ET_BUILDER_PRODUCT_VERSION : ( defined( 'ET_CORE_VERSION' ) ? ET_CORE_VERSION : null );
if ( in_array( strtolower( $template ), array( 'divi', 'extra' ), true ) || wsg_match_slugs( $active, array( 'divi-builder' ) ) || $divi_version ) {
	$builders['active'][]         = 'divi';
	$builders['versions']['divi'] = $divi_version ? $divi_version : wp_get_theme( $template )->get( 'Version' );
	$et                           = (array) get_option( 'et_divi', array() );
	$on                           = array();
	foreach ( $et as $k => $v ) {
		if ( 0 === strpos( $k, 'divi_seo_' ) && 'on' === $v ) {
			$on[] = $k;
		}
	}
	$builders['seo_output']['divi'] = array( 'enabled_options' => $on, 'evidence' => 'docs-only' );
	if ( $on && 'none' !== $seo['adapter'] ) {
		$add( 'builder-seo-output', 'high', array( 'seo-writes' ), 'Divi Theme Options > SEO is enabled (' . implode( ', ', $on ) . ') while ' . $seo['name'] . ' is active.' );
	}
}
if ( 'flatsome' === $template ) {
	$builders['active'][]             = 'flatsome';
	$builders['versions']['flatsome'] = wp_get_theme( 'flatsome' )->get( 'Version' );
}
foreach ( array( 'FL_BUILDER_VERSION' => 'beaver-builder', 'WPB_VC_VERSION' => 'wpbakery', 'CT_VERSION' => 'oxygen', 'BRIZY_VERSION' => 'brizy', 'TVE_VERSION' => 'thrive-architect' ) as $const => $name ) {
	if ( defined( $const ) ) {
		$builders['other'][] = array( 'name' => $name, 'version' => constant( $const ) );
	}
}

global $wpdb;
$types  = array_values( get_post_types( array( 'public' => true ) ) );
$in     = "'" . implode( "','", array_map( 'esc_sql', $types ) ) . "'";
$base   = "FROM {$wpdb->posts} p WHERE p.post_status = 'publish' AND p.post_type IN ($in)";
$meta_c = function ( $key, $value ) use ( $wpdb, $in ) {
	return (int) $wpdb->get_var(
		$wpdb->prepare(
			"SELECT COUNT(DISTINCT p.ID) FROM {$wpdb->posts} p JOIN {$wpdb->postmeta} m ON m.post_id = p.ID WHERE p.post_status = 'publish' AND p.post_type IN ($in) AND m.meta_key = %s AND m.meta_value = %s",
			$key,
			$value
		)
	);
};
$total = (int) $wpdb->get_var( "SELECT COUNT(*) $base" );
$usage = array(
	'elementor' => $meta_c( '_elementor_edit_mode', 'builder' ),
	'bricks'    => $meta_c( '_bricks_editor_mode', 'bricks' ),
	'divi4'     => (int) $wpdb->get_var( "SELECT COUNT(*) $base AND p.post_content LIKE '%[et\\_pb\\_section%'" ),
	'divi5'     => (int) $wpdb->get_var( "SELECT COUNT(*) $base AND p.post_content LIKE '%<!-- wp:divi/%'" ),
	'flatsome'  => (int) $wpdb->get_var( "SELECT COUNT(*) $base AND p.post_content LIKE '%[ux\\_%'" ),
	'blocks'    => (int) $wpdb->get_var( "SELECT COUNT(*) $base AND p.post_content LIKE '%<!-- wp:%' AND p.post_content NOT LIKE '%<!-- wp:divi/%'" ),
	'total'     => $total,
);
$builders['usage'] = $usage;
$fp['builders']    = $builders;

// ---------------------------------------------------------------------------
// Theme
// ---------------------------------------------------------------------------

$stylesheet = get_stylesheet();
$parent     = $theme->parent() ? $theme->parent() : $theme;
$map        = array(
	'hello-elementor'   => 'hello-elementor',
	'hello-biz'         => 'hello-elementor',
	'astra'             => 'astra',
	'generatepress'     => 'generatepress',
	'kadence'           => 'kadence',
	'oceanwp'           => 'oceanwp',
	'blocksy'           => 'blocksy',
	'neve'              => 'neve',
	'flatsome'          => 'flatsome',
	'twentytwentyfive'  => 'block-themes',
	'twentytwentyfour'  => 'block-themes',
	'twentytwentythree' => 'block-themes',
	'twentytwentytwo'   => 'block-themes',
	'divi'              => 'divi',
	'extra'             => 'divi',
	'bricks'            => 'bricks',
);
$t = array(
	'adapter'     => isset( $map[ strtolower( $template ) ] ) ? $map[ strtolower( $template ) ] : 'generic',
	'stylesheet'  => $stylesheet,
	'template'    => $template,
	'name'        => $parent->get( 'Name' ),
	'version'     => $parent->get( 'Version' ),
	'child'       => $stylesheet !== $template,
	'child_name'  => $stylesheet !== $template ? $theme->get( 'Name' ) : null,
	'block_theme' => function_exists( 'wp_is_block_theme' ) ? wp_is_block_theme() : false,
	'schema'      => array( 'emits' => 'unknown', 'switch' => null, 'enabled' => null ),
	'breadcrumbs' => array( 'source' => 'unknown', 'setting' => null, 'value' => null ),
	'notes'       => array(),
);

switch ( $t['adapter'] ) {
	case 'astra':
		$t['schema'] = array( 'emits' => 'microdata', 'switch' => 'filter astra_schema_enabled', 'enabled' => (bool) apply_filters( 'astra_schema_enabled', true ) );
		$pos         = function_exists( 'astra_get_option' ) ? astra_get_option( 'breadcrumb-position' ) : null;
		$t['breadcrumbs'] = array( 'source' => ( $pos && 'none' !== $pos ) ? 'theme' : 'none', 'setting' => 'astra option breadcrumb-position', 'value' => $pos );
		break;
	case 'generatepress':
		$type        = apply_filters( 'generate_schema_type', 'microdata' );
		$t['schema'] = array( 'emits' => 'microdata', 'switch' => 'filter generate_schema_type', 'enabled' => 'microdata' === $type );
		$t['breadcrumbs']['source'] = 'none';
		break;
	case 'kadence':
		$kad         = function_exists( '\Kadence\kadence' ) ? \Kadence\kadence() : null;
		$opt         = $kad ? (bool) $kad->option( 'microdata' ) : null;
		$t['schema'] = array( 'emits' => 'microdata', 'switch' => 'kadence option microdata + filter kadence_microdata', 'enabled' => null === $opt ? null : ( $opt && apply_filters( 'kadence_microdata', true, 'wp-detect' ) ) );
		$engine      = $kad ? $kad->option( 'breadcrumb_engine' ) : null;
		$t['breadcrumbs'] = array( 'source' => $engine ? 'seo-plugin' : 'theme', 'setting' => 'kadence option breadcrumb_engine', 'value' => $engine );
		break;
	case 'oceanwp':
		$t['schema']      = array( 'emits' => 'microdata', 'switch' => 'theme_mod ocean_schema_markup', 'enabled' => (bool) get_theme_mod( 'ocean_schema_markup', true ) );
		$t['breadcrumbs'] = array( 'source' => get_theme_mod( 'ocean_breadcrumbs', true ) ? 'theme' : 'none', 'setting' => 'theme_mod ocean_breadcrumbs', 'value' => (bool) get_theme_mod( 'ocean_breadcrumbs', true ) );
		if ( 'post-title' !== get_theme_mod( 'ocean_blog_single_page_header_title', 'blog' ) ) {
			$t['notes'][] = 'Single posts print "Blog" as the H1 (theme_mod ocean_blog_single_page_header_title); the post title is not the H1.';
		}
		break;
	case 'blocksy':
		$val         = function_exists( 'blocksy_get_theme_mod' ) ? blocksy_get_theme_mod( 'enable_schema_org_markup', 'yes' ) : get_theme_mod( 'enable_schema_org_markup', 'yes' );
		$t['schema'] = array( 'emits' => 'microdata', 'switch' => 'theme_mod enable_schema_org_markup', 'enabled' => 'yes' === $val );
		$src         = function_exists( 'blocksy_get_theme_mod' ) ? blocksy_get_theme_mod( 'breadcrumbs_source', 'default' ) : get_theme_mod( 'breadcrumbs_source', 'default' );
		$t['breadcrumbs'] = array( 'source' => 'default' === $src ? 'theme' : 'seo-plugin', 'setting' => 'theme_mod breadcrumbs_source', 'value' => $src );
		break;
	case 'hello-elementor':
	case 'neve':
	case 'block-themes':
		$t['schema'] = array( 'emits' => 'none', 'switch' => null, 'enabled' => false );
		$t['breadcrumbs']['source'] = 'neve' === $t['adapter'] ? 'seo-plugin' : 'none';
		break;
}

if ( 'hello-elementor' === $t['adapter'] ) {
	$hello_meta = 'true' !== get_option( 'hello_elementor_settings_description_meta_tag' ) && apply_filters( 'hello_elementor_description_meta_tag', true );
	$t['meta_description'] = array( 'emits' => $hello_meta, 'switch' => 'option hello_elementor_settings_description_meta_tag = true (Hello > Settings) or filter hello_elementor_description_meta_tag' );
	if ( $hello_meta && 'none' !== $seo['adapter'] ) {
		$add( 'theme-seo-output', 'high', array(), 'Hello Elementor prints its own <meta name="description"> from the excerpt on every singular page with one (products included), next to the ' . $seo['name'] . ' description. Turn on Hello > Settings > "Disable description meta tag".' );
	}
}

if ( $wsg_http ) {
	$latest = get_posts( array( 'post_type' => 'post', 'post_status' => 'publish', 'numberposts' => 1, 'fields' => 'ids' ) );
	$probe  = wsg_render_summary( $latest ? get_permalink( $latest[0] ) : $home );
	if ( isset( $probe['microdata'] ) ) {
		$t['rendered'] = $probe;
		if ( 'unknown' === $t['schema']['emits'] || 'none' === $t['schema']['emits'] ) {
			$t['schema']['emits'] = $probe['microdata'] ? 'microdata' : $t['schema']['emits'];
		}
		if ( $probe['microdata'] && $probe['jsonld'] && 'none' !== $seo['adapter'] ) {
			$add( 'theme-schema-duplicate', 'medium', array( 'schema-writes' ), 'Theme prints schema.org microdata (' . implode( ', ', array_slice( $probe['microdata'], 0, 6 ) ) . ') next to the ' . $seo['name'] . ' JSON-LD graph.' );
		}
	}
} else {
	$fp['unknown'][] = 'theme.rendered';
}
$fp['theme'] = $t;

// ---------------------------------------------------------------------------
// Other
// ---------------------------------------------------------------------------

$llms_plugins = array_values(
	array_filter(
		$active,
		function ( $b ) {
			return false !== strpos( strtok( $b, '/' ), 'llms' );
		}
	)
);
$fp['other'] = array(
	'cache'            => wsg_match_slugs( $active, array( 'wp-rocket', 'litespeed-cache', 'w3-total-cache', 'wp-super-cache', 'wp-fastest-cache', 'sg-cachepress', 'breeze', 'autoptimize', 'perfmatters', 'flying-press', 'nitropack', 'cache-enabler', 'hummingbird-performance', 'wp-optimize', 'swift-performance-lite', 'comet-cache', 'powered-cache' ) ),
	'redirects'        => $redirect_plugins,
	'multilingual'     => wsg_match_slugs( $active, array( 'sitepress-multilingual-cms', 'polylang', 'polylang-pro', 'translatepress-multilingual', 'weglot', 'gtranslate' ) ),
	'llms_txt_plugins' => $llms_plugins,
	'active_plugins'   => $active,
);

// ---------------------------------------------------------------------------
// Write permissions
// ---------------------------------------------------------------------------

$blocked = array();
foreach ( $fp['conflicts'] as $c ) {
	foreach ( $c['blocks'] as $b ) {
		$blocked[ $b ] = true;
	}
}
$fp['writes'] = array(
	'seo'       => ! isset( $blocked['seo-writes'] ) && 'none' !== $seo['adapter'],
	'schema'    => ! isset( $blocked['schema-writes'] ),
	'content'   => true,
	'robots'    => ! isset( $blocked['robots-writes'] ),
	'redirects' => ! isset( $blocked['redirect-writes'] ),
);

// Markers: plugins (Elementor's logger, for one) can print notices into the same stream at shutdown.
echo "-----BEGIN WP-SEO-GEO FINGERPRINT-----\n";
echo wp_json_encode( $fp, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n";
echo "-----END WP-SEO-GEO FINGERPRINT-----\n";
