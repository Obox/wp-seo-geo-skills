<?php
/**
 * Content fixtures with planted on-page and site-structure issues for the core skills
 * (wp-seo-page, wp-seo-audit, wp-meta-optimizer, wp-internal-links, wp-keyword-research,
 * wp-content-refresh). Idempotent: posts are matched by slug and rewritten.
 *
 *   wp eval-file evals/verify/core-fixtures.php --user=admin
 *
 * Planted issues (slug: issue):
 *   cf-widget-cleaning-guide   good hub-linked post, links to the others
 *   cf-widget-cleaning-tips    cannibalizes "widget cleaning" with the guide
 *   cf-duplicate-a / -b        identical titles
 *   cf-orphan-widget-care      no inbound content links
 *   cf-broken-links            links to /cf-does-not-exist/ and to ?p=<guide id> (redirect)
 *   cf-two-h1                  two H1 headings in content, image without alt
 *   cf-heading-skip            H2 then H4
 *   cf-stale-2023              "in 2023" references, modified date in 2023
 *   cf-widgets-hub (page)      hub linking to the guide and tips
 */

function cf_post( $slug, $title, $content, $type = 'post', $extra = array() ) {
	$existing = get_page_by_path( $slug, OBJECT, $type );
	$args     = array_merge(
		array(
			'post_type'    => $type,
			'post_status'  => 'publish',
			'post_name'    => $slug,
			'post_title'   => $title,
			'post_content' => $content,
		),
		$extra
	);
	if ( $existing ) {
		$args['ID'] = $existing->ID;
	}
	return wp_insert_post( wp_slash( $args ) );
}

function cf_p( $t ) {
	return "<!-- wp:paragraph -->\n<p>$t</p>\n<!-- /wp:paragraph -->\n\n";
}
function cf_h( $t, $l = 2 ) {
	$attr = 2 === $l ? '' : ' {"level":' . $l . '}';
	return "<!-- wp:heading$attr -->\n<h$l class=\"wp-block-heading\">$t</h$l>\n<!-- /wp:heading -->\n\n";
}

$home  = home_url( '/' );
$lorem = 'Widgets collect dust in their joints, and a soft brush with warm water removes most of it without scratching the finish. Dry each part before reassembly so the bearings do not rust.';

$tips  = cf_post( 'cf-widget-cleaning-tips', 'Widget Cleaning Tips', cf_p( 'Quick widget cleaning tips for busy owners. ' . $lorem ) . cf_h( 'Daily widget cleaning' ) . cf_p( $lorem ) );
$guide = cf_post( 'cf-widget-cleaning-guide', 'Widget Cleaning: The Complete Guide', '' );
$care  = cf_post( 'cf-orphan-widget-care', 'Widget Care Between Cleanings', cf_p( 'Widget care between cleanings keeps the finish bright. ' . $lorem ) . cf_h( 'Storage' ) . cf_p( $lorem ) );
$dupa  = cf_post( 'cf-duplicate-a', 'Widget Sizes Explained', cf_p( 'Small, medium, and large widgets. ' . $lorem ) );
$dupb  = cf_post( 'cf-duplicate-b', 'Widget Sizes Explained', cf_p( 'Choosing a widget size for your space. ' . $lorem ) );

cf_post(
	'cf-widget-cleaning-guide',
	'Widget Cleaning: The Complete Guide',
	cf_p( 'This guide covers widget cleaning from start to finish. ' . $lorem )
	. cf_h( 'What you need' ) . cf_p( 'A soft brush, warm water, and a lint-free cloth. See our <a href="' . get_permalink( $tips ) . '">widget cleaning tips</a> and the notes on <a href="' . get_permalink( $dupa ) . '">widget sizes</a>.' )
	. cf_h( 'Step by step' ) . cf_p( $lorem . ' ' . $lorem )
	. cf_h( 'How often should you clean a widget?' ) . cf_p( 'Most owners clean a widget every two weeks. Widget care between cleanings matters as much as the cleaning itself.' )
);

$broken = cf_post( 'cf-broken-links', 'Widget Troubleshooting', cf_p( 'If a widget squeaks, read the <a href="' . $home . 'cf-does-not-exist/">lubrication page</a> or the <a href="' . add_query_arg( 'p', $guide, $home ) . '">cleaning guide</a>. ' . $lorem ) );
$twoh1  = cf_post( 'cf-two-h1', 'Widget Materials', cf_h( 'Widget Materials', 1 ) . cf_p( $lorem ) . cf_h( 'Steel and brass widgets', 1 ) . "<!-- wp:image -->\n<figure class=\"wp-block-image\"><img src=\"" . $home . "wp-content/uploads/cf-material.jpg\"/></figure>\n<!-- /wp:image -->\n\n" . cf_p( $lorem ) );
$skip   = cf_post( 'cf-heading-skip', 'Widget Assembly', cf_p( $lorem ) . cf_h( 'Before you start' ) . cf_p( $lorem ) . cf_h( 'Torque settings', 4 ) . cf_p( $lorem ) );
$stale  = cf_post( 'cf-stale-2023', 'Best Widgets of 2023', cf_p( 'In 2023 the best widget was the Model 3. As of 2023, prices start at $40. ' . $lorem ) . cf_h( 'Our 2023 picks' ) . cf_p( $lorem ), 'post', array( 'post_date' => '2023-03-01 10:00:00', 'post_date_gmt' => '2023-03-01 10:00:00' ) );
global $wpdb;
$wpdb->update( $wpdb->posts, array( 'post_modified' => '2023-03-02 10:00:00', 'post_modified_gmt' => '2023-03-02 10:00:00' ), array( 'ID' => $stale ) );
clean_post_cache( $stale );

$hub = cf_post( 'cf-widgets-hub', 'Widgets Hub', cf_p( 'Everything about widgets: start with the <a href="' . get_permalink( $guide ) . '">complete widget cleaning guide</a>, then read <a href="' . get_permalink( $tips ) . '">click here</a>, <a href="' . get_permalink( $broken ) . '">troubleshooting</a>, <a href="' . get_permalink( $twoh1 ) . '">materials</a>, <a href="' . get_permalink( $skip ) . '">assembly</a>, <a href="' . get_permalink( $stale ) . '">best widgets</a>, and <a href="' . get_permalink( $dupb ) . '">sizes</a>.' ), 'page' );

echo wp_json_encode( compact( 'guide', 'tips', 'care', 'dupa', 'dupb', 'broken', 'twoh1', 'skip', 'stale', 'hub' ) ), "\n";
