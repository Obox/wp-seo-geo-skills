<?php
// Usage: WRITE_SUITE=<slug> WRITE_POST=<id> wp eval-file write-test.php
// Writes known SEO values straight into the meta keys each suite documents,
// so the front end can be checked for whether a direct write is honored.
// Test sites only.
$suite = getenv( 'WRITE_SUITE' );
$id    = (int) getenv( 'WRITE_POST' );
$t     = 'WTEST Title';
$d     = 'WTEST description text.';
$c     = 'https://example.com/wtest-canonical/';

$writes = array(
	'wordpress-seo'       => array(
		'_yoast_wpseo_title'               => $t,
		'_yoast_wpseo_metadesc'            => $d,
		'_yoast_wpseo_canonical'           => $c,
		'_yoast_wpseo_meta-robots-noindex' => '1',
	),
	'seo-by-rank-math'    => array(
		'rank_math_title'         => $t,
		'rank_math_description'   => $d,
		'rank_math_canonical_url' => $c,
		'rank_math_robots'        => array( 'noindex', 'follow' ),
	),
	'all-in-one-seo-pack' => array(
		'_aioseo_title'       => $t,
		'_aioseo_description' => $d,
	),
	'siteseo'             => array(
		'_siteseo_titles_title'    => $t,
		'_siteseo_titles_desc'     => $d,
		'_siteseo_robots_canonical' => $c,
		'_siteseo_robots_index'    => 'yes',
	),
	'surerank'            => array(
		'surerank_settings_page_title'       => $t,
		'surerank_settings_page_description' => $d,
		'surerank_settings_canonical_url'    => $c,
		'surerank_settings_post_no_index'    => 'yes',
	),
	'wp-seopress'         => array(
		'_seopress_titles_title'    => $t,
		'_seopress_titles_desc'     => $d,
		'_seopress_robots_canonical' => $c,
		'_seopress_robots_index'    => 'yes',
	),
	'autodescription'     => array(
		'_genesis_title'         => $t,
		'_genesis_description'   => $d,
		'_genesis_canonical_uri' => $c,
		'_genesis_noindex'       => 1,
	),
	'slim-seo'            => array(
		'slim_seo' => array(
			'title'       => $t,
			'description' => $d,
			'canonical'   => $c,
			'noindex'     => 1,
		),
	),
);

if ( 'clear' === getenv( 'WRITE_MODE' ) ) {
	foreach ( $writes as $set ) {
		foreach ( array_keys( $set ) as $k ) {
			delete_post_meta( $id, $k );
		}
	}
	echo "cleared\n";
	return;
}
foreach ( $writes[ $suite ] as $k => $v ) {
	update_post_meta( $id, $k, $v );
}
echo "wrote " . implode( ', ', array_keys( $writes[ $suite ] ) ) . "\n";
