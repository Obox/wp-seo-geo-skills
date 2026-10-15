<?php
// wp eval-file probe-templates.php   (one suite active) — dumps title/description template settings.
$out = array();
$pick = function ( $arr, $re ) {
	$r = array();
	foreach ( (array) $arr as $k => $v ) {
		if ( preg_match( $re, (string) $k ) ) {
			$r[ $k ] = $v;
		}
	}
	return $r;
};
if ( defined( 'WPSEO_VERSION' ) ) {
	$out['wpseo_titles'] = $pick( get_option( 'wpseo_titles' ), '/^(title|metadesc|noindex)-(post|page|product|tax-category|tax-product_cat|tax-product_tag|home-wpseo|author-wpseo|archive-wpseo|ptarchive-product)$|^separator$/' );
}
if ( defined( 'RANK_MATH_VERSION' ) ) {
	$out['rank-math-options-titles'] = $pick( get_option( 'rank-math-options-titles' ), '/^(pt_(post|page|product)_(title|description|robots|custom_robots|default_rich_snippet)|tax_(category|product_cat)_(title|description|robots|custom_robots)|title_separator|homepage_title|noindex_empty_taxonomies)$/' );
	$out['rank_math_modules']        = get_option( 'rank_math_modules' );
}
if ( defined( 'AIOSEO_VERSION' ) ) {
	$o = json_decode( get_option( 'aioseo_options' ), true );
	$d = json_decode( get_option( 'aioseo_options_dynamic' ), true );
	$out['aioseo_options.searchAppearance.global'] = isset( $o['searchAppearance']['global'] ) ? $pick( $o['searchAppearance']['global'], '/separator|siteTitle|metaDescription/' ) : null;
	foreach ( array( 'post', 'page', 'product' ) as $pt ) {
		$out[ "aioseo_options_dynamic.postTypes.$pt" ] = isset( $d['searchAppearance']['postTypes'][ $pt ] ) ? $pick( $d['searchAppearance']['postTypes'][ $pt ], '/^(title|metaDescription|show|advanced)$/' ) : null;
	}
	$out['aioseo_options_dynamic.taxonomies.product_cat'] = isset( $d['searchAppearance']['taxonomies']['product_cat'] ) ? $pick( $d['searchAppearance']['taxonomies']['product_cat'], '/^(title|metaDescription|show)$/' ) : null;
}
if ( defined( 'SITESEO_VERSION' ) ) {
	$t = get_option( 'siteseo_titles_option_name' );
	$out['siteseo_titles_option_name'] = $pick( $t, '/^titles_(sep|single_titles|tax_titles|home_site_title|home_site_desc)$/' );
}
if ( defined( 'SEOPRESS_VERSION' ) ) {
	$t = get_option( 'seopress_titles_option_name' );
	$out['seopress_titles_option_name'] = $pick( $t, '/^seopress_titles_(sep|single_titles|tax_titles|home_site_title|home_site_desc)$/' );
}
if ( defined( 'SURERANK_VERSION' ) ) {
	$keys = array();
	foreach ( wp_load_alloptions() as $k => $v ) {
		if ( 0 === strpos( $k, 'surerank' ) ) {
			$keys[] = $k;
		}
	}
	$out['surerank_option_names'] = $keys;
	$s                            = get_option( 'surerank_settings' );
	$out['surerank_settings']     = is_array( $s ) ? $pick( $s, '/title|description|separator|robots|no_index|product/' ) : $s;
}
if ( defined( 'THE_SEO_FRAMEWORK_VERSION' ) ) {
	$out['autodescription-site-settings'] = $pick( get_option( 'autodescription-site-settings' ), '/title|description|noindex|separator|sitemap/' );
}
if ( defined( 'SLIM_SEO_VER' ) ) {
	$out['slim_seo'] = get_option( 'slim_seo' );
}
echo wp_json_encode( $out, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES );
