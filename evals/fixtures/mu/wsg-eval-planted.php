<?php
/**
 * Plugin Name: WSG eval planted issues
 * Description: Eval-only. Copied into the probe's mu-plugins by evals/run.py for the duration of a combo, then removed.
 *
 * Planted: GPTBot blocked in the virtual robots.txt (wp-ai-crawlers, wp-seo-audit), and a second Product entity
 * (theme-style microdata) on /product/probe-simple/ (wp-schema, wp-ecommerce-seo).
 */

add_filter(
	'robots_txt',
	function ( $output ) {
		return rtrim( $output ) . "\n\nUser-agent: GPTBot\nDisallow: /\n";
	},
	999
);

add_action(
	'wp_footer',
	function () {
		if ( function_exists( 'is_product' ) && is_product() && 'probe-simple' === get_post_field( 'post_name', get_queried_object_id() ) ) {
			echo '<div itemscope itemtype="https://schema.org/Product"><meta itemprop="name" content="Probe Simple"></div>';
		}
	}
);
