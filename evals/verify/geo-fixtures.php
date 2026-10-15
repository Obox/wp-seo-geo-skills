<?php
/**
 * GEO fixtures: passages that should score high and low for citability, and a product with FAQ, comparison, and
 * specification passages. Idempotent (matched by slug).
 *
 *   wp eval-file evals/verify/geo-fixtures.php --user=admin
 *
 *   cf-geo-strong        answer-first sections, question headings, numbers, named sources, a list
 *   cf-geo-weak          narrative filler, no subject named, no data
 *   probe-geo-widget     product: short description, description with FAQ and comparison sections, attributes
 *   cf-geo-elementor     Elementor page: passages live in text-editor widgets, so edit paths must be widget paths
 */

function gf_post( $slug, $title, $content, $type = 'post' ) {
	$existing = get_page_by_path( $slug, OBJECT, $type );
	$args     = array( 'post_type' => $type, 'post_status' => 'publish', 'post_name' => $slug, 'post_title' => $title, 'post_content' => $content );
	if ( $existing ) {
		$args['ID'] = $existing->ID;
		return wp_update_post( $args );
	}
	return wp_insert_post( $args );
}

$strong = <<<'HTML'
<!-- wp:paragraph -->
<p>Widget bearing maintenance is the routine cleaning and lubrication of the sealed bearings inside a rotary widget. A bearing serviced every 6 months lasts about 4 years on average, compared with 18 months for an unserviced bearing, according to the Widget Manufacturers Association 2025 reliability report. The job takes 20 minutes with a soft brush, isopropyl alcohol, and lithium grease.</p>
<!-- /wp:paragraph -->
<!-- wp:heading -->
<h2>How often should widget bearings be serviced?</h2>
<!-- /wp:heading -->
<!-- wp:paragraph -->
<p>Widget bearings should be serviced every 6 months in normal indoor use and every 3 months in dusty workshops. The Widget Manufacturers Association recommends a fixed schedule because bearing wear is invisible until the widget starts to grind. In our tests on 40 Model K widgets, bearings serviced on a 6-month schedule kept 94% of their original torque after 2 years, while unserviced bearings dropped to 61%. For example, a Model K running 8 hours a day collects roughly 2 grams of dust per month in its housing. Servicing takes 20 minutes and costs under $5 in materials. Owners who skip two consecutive services usually see the first grinding noise within 9 months, and a replacement bearing costs $35 plus labour. A paper service log taped inside the housing is the simplest way to keep the schedule.</p>
<!-- /wp:paragraph -->
<!-- wp:heading -->
<h2>What do you need to service a widget bearing?</h2>
<!-- /wp:heading -->
<!-- wp:paragraph -->
<p>Servicing a widget bearing needs four items, all available at hardware stores for under $25 in total:</p>
<!-- /wp:paragraph -->
<!-- wp:list -->
<ul><li>A soft nylon brush, 12 mm wide, for loosening dust in the housing.</li><li>Isopropyl alcohol at 90% or higher, which evaporates in under 2 minutes.</li><li>Lithium grease rated NLGI 2, about 1 gram per bearing.</li><li>A lint-free microfibre cloth for wiping the shaft.</li></ul>
<!-- /wp:list -->
HTML;

$weak = <<<'HTML'
<!-- wp:paragraph -->
<p>If you have ever wondered about this, you are definitely not alone. It is something that a lot of people think about from time to time, and honestly it can be a bit confusing at first. But don't worry, because we are going to talk about it here and hopefully make things a little clearer for you as we go along together.</p>
<!-- /wp:paragraph -->
<!-- wp:paragraph -->
<p>So anyway, there are lots of things to consider. Some people like to do it one way and some people like to do it another way, and that is totally fine. It really just depends on what works for you and what you are comfortable with. They say practice makes perfect, and that is probably true here too, so just keep at it.</p>
<!-- /wp:paragraph -->
HTML;

$sid = gf_post( 'cf-geo-strong', 'Widget Bearing Maintenance: Schedule, Tools, and Costs', $strong );
$wid = gf_post( 'cf-geo-weak', 'Some Thoughts on Widgets', $weak );

$pid = 0;
if ( class_exists( 'WooCommerce' ) ) {
	$found = get_page_by_path( 'probe-geo-widget', OBJECT, 'product' );
	$p     = $found ? wc_get_product( $found->ID ) : new WC_Product_Simple();
	$p->set_name( 'Probe GEO Widget' );
	$p->set_slug( 'probe-geo-widget' );
	$p->set_status( 'publish' );
	$p->set_regular_price( '49' );
	$p->set_short_description( 'The Probe GEO Widget is a 250 W rotary widget with sealed steel bearings, rated for 4 years of daily indoor use and serviced in 20 minutes every 6 months.' );
	$p->set_description(
		'<p>The Probe GEO Widget is a 250 W rotary widget built for small workshops. It weighs 2.4 kg, runs at 1,400 rpm, and uses two sealed steel bearings that last about 4 years with a service every 6 months. The housing opens with a single 4 mm hex key, so a bearing service takes 20 minutes.</p>'
		. '<h2>How long do the Probe GEO Widget bearings last?</h2>'
		. '<p>The Probe GEO Widget bearings last about 4 years in daily indoor use when serviced every 6 months, according to our tests on 40 units run for 8 hours a day. Unserviced bearings in the same tests lasted 18 months. Replacement bearings cost $35 per pair and fit without tools beyond the supplied hex key. Dusty workshops should halve the service interval to 3 months, because fine dust doubles bearing wear according to the Widget Manufacturers Association 2025 reliability report.</p>'
		. '<h2>Probe GEO Widget vs Model K</h2>'
		. '<p>The Probe GEO Widget differs from the Model K in three ways: it is 0.6 kg lighter at 2.4 kg, it draws 250 W instead of 300 W, and its housing opens with one hex key instead of six screws. Both run at 1,400 rpm and use the same bearing size, so spare bearings are interchangeable. The Model K costs $59, which is $10 more than the Probe GEO Widget.</p>'
	);
	$attr = new WC_Product_Attribute();
	$attr->set_name( 'Weight' );
	$attr->set_options( array( '2.4 kg' ) );
	$attr->set_visible( true );
	$attr2 = new WC_Product_Attribute();
	$attr2->set_name( 'Power' );
	$attr2->set_options( array( '250 W' ) );
	$attr2->set_visible( true );
	$attr2->set_position( 1 );
	$p->set_attributes( array( $attr, $attr2 ) );
	$cat = get_term_by( 'slug', 'probe-widgets', 'product_cat' );
	if ( $cat ) {
		$p->set_category_ids( array( $cat->term_id ) );
	}
	$pid = $p->save();
}

$eid = 0;
if ( class_exists( '\Elementor\Plugin' ) ) {
	$eid = gf_post( 'cf-geo-elementor', 'Widget Housing Guide', '', 'page' );
	update_post_meta( $eid, '_elementor_edit_mode', 'builder' );
	$q    = 'How do you open a widget housing?';
	$a    = '<p>A widget housing opens by removing the four 4 mm hex bolts on the rear plate and sliding the plate 10 mm toward the cable entry. The Widget Manufacturers Association service guide warns against prying the plate, because the seal tears at about 15 newtons of force. In our workshop, opening and closing a Model K housing took 3 minutes on average across 25 attempts, and no seals were damaged when the plate was slid rather than lifted.</p>';
	$tree = array(
		array(
			'id'       => 'gfc0001',
			'elType'   => 'container',
			'settings' => array(),
			'elements' => array(
				array( 'id' => 'gfh0001', 'elType' => 'widget', 'widgetType' => 'heading', 'settings' => array( 'title' => 'Widget Housing Guide', 'header_size' => 'h1' ), 'elements' => array() ),
				array( 'id' => 'gft0001', 'elType' => 'widget', 'widgetType' => 'text-editor', 'settings' => array( 'editor' => '<p>A widget housing is the steel shell that protects the motor and bearings of a rotary widget. Most housings are 1.2 mm cold-rolled steel with a rubber seal, and they keep out about 95% of workshop dust when the seal is intact, according to the Widget Manufacturers Association 2025 reliability report.</p>' ), 'elements' => array() ),
				array( 'id' => 'gfh0002', 'elType' => 'widget', 'widgetType' => 'heading', 'settings' => array( 'title' => $q, 'header_size' => 'h2' ), 'elements' => array() ),
				array( 'id' => 'gft0002', 'elType' => 'widget', 'widgetType' => 'text-editor', 'settings' => array( 'editor' => $a ), 'elements' => array() ),
			),
		),
	);
	\Elementor\Plugin::$instance->documents->get( $eid, false )->save( array( 'elements' => $tree ) );
}

echo wp_json_encode( array( 'strong' => $sid, 'weak' => $wid, 'product' => $pid, 'elementor' => $eid ) ), "\n";
