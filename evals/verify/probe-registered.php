<?php
// Usage: wp eval-file probe-registered.php
// Prints what the active plugins registered with WordPress: post and term meta
// (with REST exposure), database tables, and sitemap state. Read-only.
global $wpdb;

$out = array(
	'wp'      => get_bloginfo( 'version' ),
	'plugins' => array(),
	'theme'   => wp_get_theme()->get_stylesheet(),
);
foreach ( get_option( 'active_plugins', array() ) as $p ) {
	$data = get_plugin_data( WP_PLUGIN_DIR . '/' . $p, false, false );
	$out['plugins'][ $p ] = $data['Version'];
}

$filter_keys = function ( $keys, $pattern ) {
	$res = array();
	foreach ( $keys as $k => $args ) {
		if ( preg_match( $pattern, $k ) ) {
			$res[ $k ] = ! empty( $args['show_in_rest'] ) ? 'rest' : 'no-rest';
		}
	}
	ksort( $res );
	return $res;
};
$seo_pattern = getenv( 'PROBE_PATTERN' ) ?: '/seo|yoast|rank_math|aioseo|surerank|siteseo|genesis|slim|_open_graph|_twitter|title|desc|robots|canonical|schema/i';

foreach ( array( 'post', 'page', 'product' ) as $type ) {
	if ( post_type_exists( $type ) ) {
		$out['post_meta'][ $type ] = $filter_keys( get_registered_meta_keys( 'post', $type ), $seo_pattern );
	}
}
$out['post_meta']['*'] = $filter_keys( get_registered_meta_keys( 'post', '' ), $seo_pattern );
foreach ( array( 'category', 'product_cat' ) as $tax ) {
	if ( taxonomy_exists( $tax ) ) {
		$out['term_meta'][ $tax ] = $filter_keys( get_registered_meta_keys( 'term', $tax ), $seo_pattern );
	}
}
$out['term_meta']['*'] = $filter_keys( get_registered_meta_keys( 'term', '' ), $seo_pattern );

$tables = $wpdb->get_col( "SELECT name FROM sqlite_master WHERE type='table'" );
if ( ! $tables ) {
	$tables = $wpdb->get_col( 'SHOW TABLES' );
}
$core = array( 'posts', 'postmeta', 'users', 'usermeta', 'terms', 'termmeta', 'term_taxonomy', 'term_relationships', 'options', 'comments', 'commentmeta', 'links' );
$out['custom_tables'] = array_values( array_filter( $tables, function ( $t ) use ( $wpdb, $core ) {
	return 0 === strpos( $t, $wpdb->prefix ) && ! in_array( substr( $t, strlen( $wpdb->prefix ) ), $core, true );
} ) );

$out['core_sitemaps_enabled'] = (bool) apply_filters( 'wp_sitemaps_enabled', (bool) get_option( 'blog_public' ) );
$out['blog_public']           = get_option( 'blog_public' );

$probe = getenv( 'PROBE_FILTERS' );
if ( $probe ) {
	global $wp_filter;
	foreach ( explode( ',', $probe ) as $hook ) {
		$out['hooks'][ $hook ] = isset( $wp_filter[ $hook ] ) ? array_keys( $wp_filter[ $hook ]->callbacks ) : array();
	}
}

echo wp_json_encode( $out, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES ), "\n";
