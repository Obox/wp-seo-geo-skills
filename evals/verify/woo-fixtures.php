<?php
/**
 * Adds the shop fixtures the WooCommerce adapter needs on top of the probe products
 * (13 simple, 15 hidden, 16 variable): an out-of-stock product, a private product,
 * a gallery image with no alt, and a thin category. Idempotent.
 *
 *   wp eval-file evals/verify/woo-fixtures.php --user=admin
 */

if ( ! class_exists( 'WooCommerce' ) ) {
	echo "WooCommerce inactive\n";
	return;
}

function wwf_product( $slug, $name, $args ) {
	$existing = get_page_by_path( $slug, OBJECT, 'product' );
	$p        = $existing ? wc_get_product( $existing->ID ) : new WC_Product_Simple();
	$p->set_name( $name );
	$p->set_slug( $slug );
	$p->set_regular_price( '19.00' );
	foreach ( $args as $k => $v ) {
		$p->{"set_$k"}( $v );
	}
	return $p->save();
}

$thin = term_exists( 'probe-thin', 'product_cat' );
$thin = $thin ? (int) $thin['term_id'] : (int) wp_insert_term( 'Probe Thin', 'product_cat', array( 'slug' => 'probe-thin' ) )['term_id'];

$img = get_page_by_path( 'wwf-gallery', OBJECT, 'attachment' );
$img = $img ? $img->ID : wp_insert_attachment(
	array(
		'post_title'     => 'WWF gallery',
		'post_name'      => 'wwf-gallery',
		'post_mime_type' => 'image/jpeg',
		'guid'           => home_url( '/wp-content/uploads/wwf-gallery.jpg' ),
	)
);
update_post_meta( $img, '_wp_attachment_image_alt', '' );
$up = wp_upload_dir();
if ( ! file_exists( $up['basedir'] . '/wwf-gallery.png' ) ) {
	wp_mkdir_p( $up['basedir'] );
	file_put_contents( $up['basedir'] . '/wwf-gallery.png', base64_decode( 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==' ) );
}
wp_update_post( array( 'ID' => $img, 'post_mime_type' => 'image/png', 'guid' => $up['baseurl'] . '/wwf-gallery.png' ) );
update_attached_file( $img, 'wwf-gallery.png' );
wp_update_attachment_metadata( $img, array( 'width' => 1, 'height' => 1, 'file' => 'wwf-gallery.png', 'sizes' => array() ) );

$oos = wwf_product( 'probe-out-of-stock', 'Probe Out of Stock', array( 'stock_status' => 'outofstock', 'short_description' => 'Out of stock probe.', 'category_ids' => array( $thin ), 'gallery_image_ids' => array( $img ) ) );
$prv = wwf_product( 'probe-private', 'Probe Private', array( 'status' => 'private' ) );

// Two products sharing boilerplate copy and one with no description at all (wp-ecommerce-seo).
$cat     = term_exists( 'probe-widgets', 'product_cat' );
$cat     = $cat ? array( (int) $cat['term_id'] ) : array();
$boiler  = 'Made from premium materials and built to last. Order today for fast delivery.';
$boa     = wwf_product( 'probe-boiler-a', 'Probe Boiler A', array( 'description' => $boiler, 'short_description' => $boiler, 'category_ids' => $cat ) );
$bob     = wwf_product( 'probe-boiler-b', 'Probe Boiler B', array( 'description' => $boiler, 'short_description' => $boiler, 'category_ids' => $cat ) );
$nodesc  = wwf_product( 'probe-no-desc', 'Probe No Description', array( 'description' => '', 'short_description' => '', 'category_ids' => $cat ) );

$simple = wc_get_product( 13 );
if ( $simple ) {
	$simple->set_gallery_image_ids( array( $img ) );
	$simple->save();
}

echo wp_json_encode( array( 'out_of_stock' => $oos, 'private' => $prv, 'thin_cat' => $thin, 'gallery_image' => $img, 'boilerplate' => array( $boa, $bob ), 'no_description' => $nodesc ) ), "\n";
