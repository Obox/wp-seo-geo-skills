<?php
// wp eval-file term-write-test.php  (env TERM_SUITE=<plugin slug>, TERM_ID=<id>, TERM_TAX=product_cat, TERM_MODE=clear)
$suite = getenv( 'TERM_SUITE' );
$id    = (int) getenv( 'TERM_ID' );
$tax   = getenv( 'TERM_TAX' ) ?: 'product_cat';
$clear = getenv( 'TERM_MODE' ) === 'clear';
$t     = $clear ? '' : 'TTEST title';
$d     = $clear ? '' : 'TTEST description';
$out   = array( 'suite' => $suite, 'term' => $id, 'mode' => $clear ? 'clear' : 'write' );

switch ( $suite ) {
	case 'wordpress-seo':
		$all = get_option( 'wpseo_taxonomy_meta', array() );
		if ( $clear ) {
			unset( $all[ $tax ][ $id ] );
		} else {
			$all[ $tax ][ $id ] = array( 'wpseo_title' => $t, 'wpseo_desc' => $d );
		}
		update_option( 'wpseo_taxonomy_meta', $all );
		$out['store'] = 'option wpseo_taxonomy_meta[tax][term_id]';
		break;
	case 'seo-by-rank-math':
		update_term_meta( $id, 'rank_math_title', $t );
		update_term_meta( $id, 'rank_math_description', $d );
		$out['store'] = 'term meta rank_math_*';
		break;
	case 'all-in-one-seo-pack':
		global $wpdb;
		$out['aioseo_terms_table'] = (bool) $wpdb->get_var( "SELECT name FROM sqlite_master WHERE name='{$wpdb->prefix}aioseo_terms'" );
		$out['store'] = 'aioseo_terms table (Pro only per vendor docs)';
		break;
	case 'siteseo':
		update_term_meta( $id, '_siteseo_titles_title', $t );
		update_term_meta( $id, '_siteseo_titles_desc', $d );
		$out['store'] = 'term meta _siteseo_*';
		break;
	case 'wp-seopress':
		update_term_meta( $id, '_seopress_titles_title', $t );
		update_term_meta( $id, '_seopress_titles_desc', $d );
		$out['store'] = 'term meta _seopress_*';
		break;
	case 'surerank':
		if ( class_exists( '\SureRank\Inc\API\Term' ) && method_exists( '\SureRank\Inc\API\Term', 'update_term_meta_common' ) ) {
			\SureRank\Inc\API\Term::update_term_meta_common( $id, array( 'page_title' => $t, 'page_description' => $d ) );
			$out['store'] = 'SureRank Term::update_term_meta_common';
		} else {
			$g = get_term_meta( $id, 'surerank_settings_general', true );
			$g = is_array( $g ) ? $g : array();
			$g['page_title'] = $t;
			$g['page_description'] = $d;
			update_term_meta( $id, 'surerank_settings_general', $g );
			$out['store'] = 'term meta surerank_settings_general';
		}
		break;
	case 'autodescription':
		$m = get_term_meta( $id, 'autodescription-term-settings', true );
		$m = is_array( $m ) ? $m : array();
		$m['doctitle'] = $t;
		$m['description'] = $d;
		update_term_meta( $id, 'autodescription-term-settings', $m );
		$out['store'] = 'term meta autodescription-term-settings[doctitle|description]';
		break;
	case 'slim-seo':
		$m = get_term_meta( $id, 'slim_seo', true );
		$m = is_array( $m ) ? $m : array();
		$m['title'] = $t;
		$m['description'] = $d;
		update_term_meta( $id, 'slim_seo', $m );
		$out['store'] = 'term meta slim_seo[title|description]';
		break;
}
echo wp_json_encode( $out );
