<?php
/**
 * Eval-only content fixtures on top of evals/verify/{core,woo,geo,builder}-fixtures.php. Idempotent.
 *
 *   wp eval-file evals/fixtures/plant.php --user=admin
 *
 * Planted (slug: issue):
 *   ev-dup-schema              post with a hand-pasted Article JSON-LD block next to the suite's own Article
 *   probe-elementor-product    product whose long description is built in Elementor (builder-owned product content)
 *
 * Suite-specific issues (bad canonical, noindex on a product, AI crawler block, a second Product block) are planted
 * by evals/run.py per combo through seo_meta.php and the eval mu-plugin, and removed after the run.
 */

function evp_post( $slug, $title, $content, $type = 'post' ) {
	$existing = get_page_by_path( $slug, OBJECT, $type );
	$args     = array(
		'post_type'    => $type,
		'post_status'  => 'publish',
		'post_name'    => $slug,
		'post_title'   => $title,
		'post_content' => $content,
	);
	if ( $existing ) {
		$args['ID'] = $existing->ID;
	}
	return wp_insert_post( wp_slash( $args ) );
}

$ld  = wp_json_encode( array( '@context' => 'https://schema.org', '@type' => 'Article', 'headline' => 'Widget Lubrication Basics', 'author' => array( '@type' => 'Person', 'name' => 'Probe Author' ) ) );
$dup = evp_post(
	'ev-dup-schema',
	'Widget Lubrication Basics',
	"<!-- wp:paragraph -->\n<p>Lubricate widget bearings every six months with a light machine oil. Wipe away the excess so dust does not stick.</p>\n<!-- /wp:paragraph -->\n\n"
	. "<!-- wp:html -->\n<script type=\"application/ld+json\">$ld</script>\n<!-- /wp:html -->\n\n"
	. "<!-- wp:heading -->\n<h2 class=\"wp-block-heading\">Which oil to use</h2>\n<!-- /wp:heading -->\n\n<!-- wp:paragraph -->\n<p>A light, non-detergent machine oil suits most widgets.</p>\n<!-- /wp:paragraph -->"
);

$out = array( 'dup_schema' => $dup );

if ( class_exists( 'WooCommerce' ) ) {
	$existing = get_page_by_path( 'probe-elementor-product', OBJECT, 'product' );
	$p        = $existing ? wc_get_product( $existing->ID ) : new WC_Product_Simple();
	$p->set_name( 'Probe Elementor Product' );
	$p->set_slug( 'probe-elementor-product' );
	$p->set_regular_price( '29.00' );
	$p->set_short_description( 'A probe product whose description is built in Elementor.' );
	$p->set_description( '<h2>Built for workshops</h2><p>The Elementor-built description of the probe product.</p>' );
	$cat = term_exists( 'probe-widgets', 'product_cat' );
	if ( $cat ) {
		$p->set_category_ids( array( (int) $cat['term_id'] ) );
	}
	$id   = $p->save();
	$data = array(
		array(
			'id'       => 'epc0001',
			'elType'   => 'container',
			'settings' => array(),
			'elements' => array(
				array( 'id' => 'eph0001', 'elType' => 'widget', 'widgetType' => 'heading', 'settings' => array( 'title' => 'Built for workshops', 'header_size' => 'h2' ), 'elements' => array() ),
				array( 'id' => 'ept0001', 'elType' => 'widget', 'widgetType' => 'text-editor', 'settings' => array( 'editor' => '<p>The Elementor-built description of the probe product.</p>' ), 'elements' => array() ),
			),
			'isInner'  => false,
		),
	);
	update_post_meta( $id, '_elementor_edit_mode', 'builder' );
	update_post_meta( $id, '_elementor_template_type', 'wp-post' );
	update_post_meta( $id, '_elementor_version', defined( 'ELEMENTOR_VERSION' ) ? ELEMENTOR_VERSION : '3.0.0' );
	update_post_meta( $id, '_elementor_data', wp_slash( wp_json_encode( $data ) ) );
	$cpt = (array) get_option( 'elementor_cpt_support', array( 'post', 'page' ) );
	if ( ! in_array( 'product', $cpt, true ) ) {
		update_option( 'elementor_cpt_support', array_values( array_unique( array_merge( $cpt, array( 'product' ) ) ) ) );
	}
	$out['elementor_product'] = $id;
}

echo wp_json_encode( $out ), "\n";
