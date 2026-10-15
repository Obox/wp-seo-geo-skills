<?php
/**
 * Test copy of the wp-schema snippet patterns (skills/wp-schema/SKILL.md). schema-snippet-test.sh installs it as a
 * must-use plugin on the probe site, checks the rendered graph, and removes it.
 */

const WSG_SAMEAS = array( 'https://www.linkedin.com/company/example' );

function wsg_test_faq_node( $url ) {
	return array(
		'@type'      => 'FAQPage',
		'@id'        => $url . '#faq',
		'mainEntity' => array(
			array(
				'@type'          => 'Question',
				'name'           => 'How often should you clean a widget?',
				'acceptedAnswer' => array( '@type' => 'Answer', 'text' => 'Once a month for daily use.' ),
			),
		),
	);
}

function wsg_test_is_faq_page() {
	return is_singular() && 'cf-widget-cleaning-guide' === get_post_field( 'post_name', get_queried_object_id() );
}

add_filter( 'rank_math/json_ld', function ( $data, $jsonld ) {
	foreach ( $data as $key => $node ) {
		if ( is_array( $node ) && isset( $node['@type'] ) && array_intersect( (array) $node['@type'], array( 'Organization', 'LocalBusiness' ) ) ) {
			$data[ $key ]['sameAs'] = array_values( array_unique( array_merge( (array) ( $node['sameAs'] ?? array() ), WSG_SAMEAS ) ) );
		}
	}
	if ( wsg_test_is_faq_page() ) {
		$data['wsg_faq'] = wsg_test_faq_node( get_permalink() );
	}
	return $data;
}, 99, 2 );

add_filter( 'wpseo_schema_graph', function ( $graph, $context ) {
	foreach ( $graph as $i => $node ) {
		if ( isset( $node['@type'] ) && array_intersect( (array) $node['@type'], array( 'Organization', 'LocalBusiness' ) ) ) {
			$graph[ $i ]['sameAs'] = array_values( array_unique( array_merge( (array) ( $node['sameAs'] ?? array() ), WSG_SAMEAS ) ) );
		}
	}
	if ( wsg_test_is_faq_page() ) {
		$graph[] = wsg_test_faq_node( get_permalink() );
	}
	return $graph;
}, 10, 2 );
