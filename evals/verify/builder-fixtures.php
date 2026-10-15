<?php
/**
 * Creates (or resets) builder-format fixture posts on the probe site for scripts/builder_content.php.
 * Bricks and Divi markup follows their published data formats; neither product is installed, so
 * these fixtures prove the parsers, not the builders' rendering.
 *
 *   wp eval-file evals/verify/builder-fixtures.php --user=admin
 */

function wbf_post( $slug, $title, $content, $meta = array() ) {
	$existing = get_page_by_path( $slug, OBJECT, 'page' );
	$id       = wp_insert_post(
		array(
			'ID'           => $existing ? $existing->ID : 0,
			'post_type'    => 'page',
			'post_status'  => 'publish',
			'post_name'    => $slug,
			'post_title'   => $title,
			'post_content' => wp_slash( $content ),
		)
	);
	foreach ( $meta as $k => $v ) {
		update_post_meta( $id, $k, is_array( $v ) ? wp_slash( $v ) : $v );
	}
	return $id;
}

$att = get_page_by_path( 'wbf-image', OBJECT, 'attachment' );
$aid = $att ? $att->ID : wp_insert_attachment(
	array(
		'post_title'     => 'WBF image',
		'post_name'      => 'wbf-image',
		'post_mime_type' => 'image/jpeg',
		'guid'           => home_url( '/wp-content/uploads/wbf.jpg' ),
	)
);
update_post_meta( $aid, '_wp_attachment_image_alt', '' );

$blocks = <<<HTML
<!-- wp:heading {"level":1} -->
<h1 class="wp-block-heading">Blocks Fixture Heading</h1>
<!-- /wp:heading -->

<!-- wp:paragraph -->
<p>Blocks body text about blue widgets with a <a href="/probe-post/">probe link</a>.</p>
<!-- /wp:paragraph -->

<!-- wp:heading -->
<h2 class="wp-block-heading">Second Level Heading</h2>
<!-- /wp:heading -->

<!-- wp:image {"id":$aid} -->
<figure class="wp-block-image"><img src="/wp-content/uploads/wbf.jpg" alt="" class="wp-image-$aid"/></figure>
<!-- /wp:image -->

<!-- wp:details -->
<details class="wp-block-details"><summary>What is a blocks fixture?</summary><!-- wp:paragraph -->
<p>A test page for the core editor path.</p>
<!-- /wp:paragraph --></details>
<!-- /wp:details -->
HTML;

$classic = '<h2>Classic Heading</h2><p>Classic body text with an <a href="https://example.org/">external link</a>.</p><h3>Classic Sub</h3><p>More classic text.</p>';

$bricks = array(
	array( 'id' => 'brxa01', 'name' => 'section', 'parent' => 0, 'children' => array( 'brxa02', 'brxa03', 'brxa04', 'brxa05' ), 'settings' => array() ),
	array( 'id' => 'brxa02', 'name' => 'heading', 'parent' => 'brxa01', 'children' => array(), 'settings' => array( 'text' => 'Bricks Fixture Heading', 'tag' => 'h1' ) ),
	array( 'id' => 'brxa03', 'name' => 'text-basic', 'parent' => 'brxa01', 'children' => array(), 'settings' => array( 'text' => 'Bricks body text for {post_title} readers.', 'tag' => 'p' ) ),
	array( 'id' => 'brxa04', 'name' => 'heading', 'parent' => 'brxa01', 'children' => array(), 'settings' => array( 'text' => 'Bricks Second Heading' ) ),
	array( 'id' => 'brxa05', 'name' => 'accordion', 'parent' => 'brxa01', 'children' => array(), 'settings' => array( 'accordions' => array( array( 'title' => 'Bricks question?', 'content' => '<p>Bricks answer.</p>' ) ) ) ),
);

$divi4 = '[et_pb_section][et_pb_row][et_pb_column type="4_4"][et_pb_heading title="Divi Four Heading" title_level="h1"][/et_pb_heading][et_pb_text]<p>Divi 4 body text.</p><h2>Divi Inline H2</h2>[/et_pb_text][et_pb_accordion][et_pb_accordion_item title="Divi question?"]<p>Divi answer.</p>[/et_pb_accordion_item][/et_pb_accordion][/et_pb_column][/et_pb_row][/et_pb_section]';

$divi5 = '<!-- wp:divi/placeholder --><!-- wp:divi/section --><!-- wp:divi/row --><!-- wp:divi/column -->'
	. '<!-- wp:divi/heading {"title":{"innerContent":{"desktop":{"value":"Divi Five Heading"}},"decoration":{"font":{"font":{"desktop":{"value":{"headingLevel":"h1"}}}}}}} /-->'
	. '<!-- wp:divi/text {"content":{"innerContent":{"desktop":{"value":"<p>Divi 5 body text.</p>"}}}} /-->'
	. '<!-- /wp:divi/column --><!-- /wp:divi/row --><!-- /wp:divi/section --><!-- /wp:divi/placeholder -->';

// Elementor probe page 22: reset to its known tree through the document API.
$elementor_tree = array(
	array(
		'id'       => 'a1b2c3d',
		'elType'   => 'container',
		'settings' => array(),
		'elements' => array(
			array( 'id' => 'h1aaaaa', 'elType' => 'widget', 'widgetType' => 'heading', 'settings' => array( 'title' => 'Edited Directly', 'header_size' => 'h1' ), 'elements' => array() ),
			array( 'id' => 'h2bbbbb', 'elType' => 'widget', 'widgetType' => 'heading', 'settings' => array( 'title' => 'Looks big but is H3', 'header_size' => 'h3', 'typography_font_size' => array( 'unit' => 'px', 'size' => 60 ) ), 'elements' => array() ),
			array( 'id' => 't1ccccc', 'elType' => 'widget', 'widgetType' => 'text-editor', 'settings' => array( 'editor' => '<p>Elementor body text with a <a href="/probe-post/">link</a>.</p>' ), 'elements' => array() ),
			array( 'id' => 'i1ddddd', 'elType' => 'widget', 'widgetType' => 'image', 'settings' => array( 'image' => array( 'url' => 'https://example.com/x.jpg', 'id' => '', 'alt' => 'Alt from widget' ) ), 'elements' => array() ),
			array( 'id' => 'f1eeeee', 'elType' => 'widget', 'widgetType' => 'accordion', 'settings' => array( 'tabs' => array( array( '_id' => 'q1', 'tab_title' => 'What is a probe?', 'tab_content' => '<p>A probe is a test.</p>' ) ) ), 'elements' => array() ),
		),
	),
);
if ( class_exists( '\Elementor\Plugin' ) && get_post( 22 ) ) {
	\Elementor\Plugin::$instance->documents->get( 22, false )->save( array( 'elements' => $elementor_tree ) );
}

$ids = array(
	'blocks'  => wbf_post( 'wbf-blocks', 'WBF Blocks', $blocks ),
	'classic' => wbf_post( 'wbf-classic', 'WBF Classic', $classic ),
	'bricks'  => wbf_post( 'wbf-bricks', 'WBF Bricks', '', array( '_bricks_editor_mode' => 'bricks', '_bricks_page_content_2' => $bricks ) ),
	'divi4'   => wbf_post( 'wbf-divi4', 'WBF Divi 4', $divi4, array( '_et_pb_use_builder' => 'on' ) ),
	'divi5'   => wbf_post( 'wbf-divi5', 'WBF Divi 5', $divi5 ),
	'attachment' => $aid,
);
echo wp_json_encode( $ids ), "\n";
