<?php
// Usage: EL_JSON=/path/to/elements.json wp eval-file elementor-test.php
// Creates a page, saves Elementor elements through the Document API, and
// prints the resulting storage. Test sites only.
$id = wp_insert_post( array(
	'post_type'   => 'page',
	'post_status' => 'publish',
	'post_title'  => 'Elementor Probe',
	'post_name'   => 'elementor-probe',
) );
$elements = json_decode( file_get_contents( getenv( 'EL_JSON' ) ), true );
$doc      = \Elementor\Plugin::$instance->documents->get( $id );
$doc->save( array( 'elements' => $elements ) );

$out = array( 'id' => $id, 'meta' => array() );
foreach ( get_post_meta( $id ) as $k => $v ) {
	$out['meta'][ $k ] = strlen( $v[0] ) > 120 ? substr( $v[0], 0, 120 ) . '…' : $v[0];
}
$out['post_content_excerpt'] = substr( get_post_field( 'post_content', $id ), 0, 300 );
$out['elementor_data_is_slashed_json'] = null !== json_decode( get_post_meta( $id, '_elementor_data', true ), true );
echo wp_json_encode( $out, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES ), "\n";
