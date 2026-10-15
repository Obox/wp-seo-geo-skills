<?php
/**
 * Builder adapter contract (references/builders/contract.md): extract_structure and apply_text_edits.
 *
 *   wp eval-file builder_content.php extract 42
 *   wp eval-file builder_content.php edit 42 b64:<base64 JSON edits>          # dry run
 *   wp eval-file builder_content.php edit 42 /path/on/server/edits.json apply # write (needs --user)
 *   wp eval-file builder_content.php rollback 42 /path/rollback.json apply    # undo a previous apply
 *
 * Edits (JSON array):
 *   {"op":"replace_text","find":"exact visible text","replace":"new text"}
 *   {"op":"set_heading_level","find":"exact heading text","level":"h2"}
 *   {"op":"set_alt","attachment_id":123,"alt":"Descriptive alt"}
 *   {"op":"set_inline_alt","src":"unique-part-of-src.jpg","alt":"Descriptive alt"}   (blocks and classic only)
 *   {"op":"add_link","find":"exact visible phrase","url":"https://same-site/target/"}  (internal links, body text only)
 *
 * Formats: elementor (write), blocks and classic (write), elementor-atomic, bricks, divi4, divi5, flatsome (dry-run only).
 * Every find must match exactly one text-bearing field. Nothing outside text, headings, and alt is touched.
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file builder_content.php ...\n" );
	exit( 1 );
}

function wbc_out( $data, $code = 0 ) {
	echo "-----BEGIN WP-SEO-GEO RESULT-----\n" . wp_json_encode( $data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n-----END WP-SEO-GEO RESULT-----\n";
	if ( $code ) {
		exit( $code );
	}
}

function wbc_text( $html ) {
	return trim( preg_replace( '/\s+/u', ' ', html_entity_decode( wp_strip_all_tags( (string) $html ), ENT_QUOTES | ENT_HTML5, 'UTF-8' ) ) );
}

/** Elementor atomic props are stored as {"$$type": "...", "value": ...}. */
function wbc_val( $v ) {
	while ( is_array( $v ) && array_key_exists( '$$type', $v ) && array_key_exists( 'value', $v ) ) {
		$v = $v['value'];
	}
	return $v;
}

function wbc_home_host() {
	return wp_parse_url( home_url(), PHP_URL_HOST );
}

/** Headings, links, and images inside an HTML fragment. */
function wbc_scan_html( $html, $path, &$s ) {
	$html = (string) $html;
	if ( '' === trim( $html ) ) {
		return;
	}
	if ( preg_match_all( '#<h([1-6])\b[^>]*>(.*?)</h\1>#is', $html, $m, PREG_SET_ORDER ) ) {
		foreach ( $m as $h ) {
			$s['headings'][] = array( 'level' => 'h' . $h[1], 'text' => wbc_text( $h[2] ), 'path' => $path, 'source' => 'inline html' );
		}
	}
	if ( preg_match_all( '#<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>#is', $html, $m, PREG_SET_ORDER ) ) {
		foreach ( $m as $a ) {
			$host            = wp_parse_url( $a[1], PHP_URL_HOST );
			$s['links'][]    = array( 'href' => $a[1], 'text' => wbc_text( $a[2] ), 'internal' => ! $host || $host === wbc_home_host(), 'path' => $path );
		}
	}
	if ( preg_match_all( '#<img\b[^>]*>#is', $html, $m ) ) {
		foreach ( $m[0] as $img ) {
			preg_match( '#\ssrc=["\']([^"\']*)["\']#i', $img, $src );
			$has_alt = preg_match( '#\salt=["\']([^"\']*)["\']#i', $img, $alt );
			preg_match( '#wp-image-(\d+)#', $img, $aid );
			$s['images'][] = array( 'src' => isset( $src[1] ) ? $src[1] : '', 'alt' => $has_alt ? html_entity_decode( $alt[1], ENT_QUOTES ) : null, 'attachment_id' => isset( $aid[1] ) ? (int) $aid[1] : null, 'path' => $path );
		}
	}
}

function wbc_add_text( $html, $path, &$s ) {
	$t = wbc_text( $html );
	if ( '' !== $t ) {
		$s['text'][] = array( 'path' => $path, 'text' => $t, 'words' => str_word_count( $t ) );
	}
	wbc_scan_html( $html, $path, $s );
}

function wbc_empty_structure() {
	return array( 'headings' => array(), 'text' => array(), 'images' => array(), 'links' => array(), 'faq' => array(), 'dynamic' => array() );
}

// ---------------------------------------------------------------------------
// Format detection
// ---------------------------------------------------------------------------

function wbc_format( $post ) {
	$id = $post->ID;
	if ( 'builder' === get_post_meta( $id, '_elementor_edit_mode', true ) && get_post_meta( $id, '_elementor_data', true ) ) {
		return 'elementor';
	}
	if ( 'bricks' === get_post_meta( $id, '_bricks_editor_mode', true ) ) {
		return 'bricks';
	}
	$c = (string) $post->post_content;
	$d5 = false !== strpos( $c, '<!-- wp:divi/' );
	$d4 = false !== strpos( $c, '[et_pb_' );
	if ( $d5 && $d4 ) {
		return 'divi-mixed';
	}
	if ( $d5 ) {
		return 'divi5';
	}
	if ( $d4 || ( 'on' === get_post_meta( $id, '_et_pb_use_builder', true ) ) ) {
		return 'divi4';
	}
	if ( preg_match( '/\[(ux_|section\b|row\b|col\b|ux_text|title\s)/', $c ) && 'flatsome' === get_template() ) {
		return 'flatsome';
	}
	return has_blocks( $c ) ? 'blocks' : 'classic';
}

function wbc_writable( $format, $structure = null ) {
	if ( in_array( $format, array( 'blocks', 'classic' ), true ) ) {
		return array( true, null );
	}
	if ( 'elementor' === $format ) {
		if ( $structure && ! empty( $structure['atomic'] ) ) {
			return array( false, 'Page contains Elementor atomic (v4) widgets; their write path is not verified. Dry-run only.' );
		}
		return array( true, null );
	}
	$why = array(
		'bricks'     => 'Bricks storage is Docs-only in the verification matrix. Dry-run only in v1; apply the change in the Bricks editor.',
		'divi4'      => 'Divi is read-only in v1. Apply the change in the Divi builder.',
		'divi5'      => 'Divi 5 content written outside the Visual Builder can become invisible to it. Read-only in v1.',
		'divi-mixed' => 'Mixed Divi 4 and Divi 5 content. Read-only.',
		'flatsome'   => 'Flatsome UX Builder content is read-only in v1. Apply the change in UX Builder.',
	);
	return array( false, isset( $why[ $format ] ) ? $why[ $format ] : 'Unsupported format.' );
}

// ---------------------------------------------------------------------------
// Extractors
// ---------------------------------------------------------------------------

function wbc_elementor_walk( $elements, $prefix, &$s ) {
	foreach ( (array) $elements as $i => $el ) {
		$id   = isset( $el['id'] ) ? $el['id'] : $i;
		$path = $prefix . '/' . $id;
		$type = isset( $el['widgetType'] ) ? $el['widgetType'] : ( isset( $el['elType'] ) ? $el['elType'] : '' );
		$set  = isset( $el['settings'] ) && is_array( $el['settings'] ) ? $el['settings'] : array();

		if ( isset( $set['__dynamic__'] ) && $set['__dynamic__'] ) {
			$s['dynamic'][] = array( 'path' => $path, 'widget' => $type, 'fields' => array_keys( (array) $set['__dynamic__'] ) );
		}
		switch ( $type ) {
			case 'heading':
				$s['headings'][] = array( 'level' => isset( $set['header_size'] ) ? $set['header_size'] : 'h2', 'text' => wbc_text( isset( $set['title'] ) ? $set['title'] : '' ), 'path' => $path . ':title', 'source' => 'heading widget' );
				break;
			case 'text-editor':
				wbc_add_text( isset( $set['editor'] ) ? $set['editor'] : '', $path . ':editor', $s );
				break;
			case 'image':
				$img           = isset( $set['image'] ) ? (array) $set['image'] : array();
				$aid           = ! empty( $img['id'] ) ? (int) $img['id'] : null;
				$s['images'][] = array( 'src' => isset( $img['url'] ) ? $img['url'] : '', 'alt' => $aid ? get_post_meta( $aid, '_wp_attachment_image_alt', true ) : ( isset( $img['alt'] ) ? $img['alt'] : null ), 'attachment_id' => $aid, 'path' => $path . ':image', 'alt_source' => $aid ? 'attachment' : 'widget setting' );
				break;
			case 'accordion':
			case 'toggle':
				foreach ( (array) ( isset( $set['tabs'] ) ? $set['tabs'] : array() ) as $j => $tab ) {
					$s['faq'][] = array( 'q' => wbc_text( isset( $tab['tab_title'] ) ? $tab['tab_title'] : '' ), 'a' => wbc_text( isset( $tab['tab_content'] ) ? $tab['tab_content'] : '' ), 'path' => "$path:tabs[$j]" );
					wbc_scan_html( isset( $tab['tab_content'] ) ? $tab['tab_content'] : '', "$path:tabs[$j].tab_content", $s );
				}
				break;
			case 'nested-accordion':
				foreach ( (array) ( isset( $set['items'] ) ? $set['items'] : array() ) as $j => $item ) {
					$s['faq'][] = array( 'q' => wbc_text( isset( $item['item_title'] ) ? $item['item_title'] : '' ), 'a' => '(answer is in child containers)', 'path' => "$path:items[$j]" );
				}
				break;
			case 'button':
				if ( ! empty( $set['link']['url'] ) ) {
					$host         = wp_parse_url( $set['link']['url'], PHP_URL_HOST );
					$s['links'][] = array( 'href' => $set['link']['url'], 'text' => wbc_text( isset( $set['text'] ) ? $set['text'] : '' ), 'internal' => ! $host || $host === wbc_home_host(), 'path' => $path . ':link' );
				}
				break;
			case 'e-heading':
				$s['atomic']     = true;
				$s['headings'][] = array( 'level' => wbc_val( isset( $set['tag'] ) ? $set['tag'] : 'h2' ) ?: 'h2', 'text' => wbc_text( wbc_val( isset( $set['title'] ) ? $set['title'] : '' ) ), 'path' => $path . ':title', 'source' => 'atomic heading' );
				break;
			case 'e-paragraph':
				$s['atomic'] = true;
				wbc_add_text( wbc_val( isset( $set['paragraph'] ) ? $set['paragraph'] : '' ), $path . ':paragraph', $s );
				break;
			case 'e-image':
				$s['atomic']   = true;
				$img           = wbc_val( isset( $set['image'] ) ? $set['image'] : array() );
				$src           = is_array( $img ) ? wbc_val( isset( $img['src'] ) ? $img['src'] : '' ) : '';
				$aid           = is_array( $src ) ? (int) wbc_val( isset( $src['id'] ) ? $src['id'] : 0 ) : 0;
				$s['images'][] = array( 'src' => is_array( $src ) ? (string) wbc_val( isset( $src['url'] ) ? $src['url'] : '' ) : (string) $src, 'alt' => $aid ? get_post_meta( $aid, '_wp_attachment_image_alt', true ) : null, 'attachment_id' => $aid ?: null, 'path' => $path . ':image', 'alt_source' => 'attachment' );
				break;
			default:
				foreach ( $set as $k => $v ) {
					if ( is_string( $v ) && false !== strpos( $v, '<' ) ) {
						wbc_add_text( $v, "$path:$k", $s );
					}
				}
		}
		if ( ! empty( $el['elements'] ) ) {
			wbc_elementor_walk( $el['elements'], $path, $s );
		}
	}
}

function wbc_bricks_extract( $id, &$s ) {
	foreach ( array( '_bricks_page_content_2' => 'content', '_bricks_page_header_2' => 'header', '_bricks_page_footer_2' => 'footer' ) as $key => $area ) {
		$els = get_post_meta( $id, $key, true );
		if ( ! is_array( $els ) ) {
			continue;
		}
		foreach ( $els as $el ) {
			$path = "$area/" . ( isset( $el['id'] ) ? $el['id'] : '?' );
			$name = isset( $el['name'] ) ? $el['name'] : '';
			$set  = isset( $el['settings'] ) ? (array) $el['settings'] : array();
			foreach ( $set as $k => $v ) {
				if ( is_string( $v ) && preg_match( '/\{[a-z_]+(:[^}]*)?\}/', $v ) ) {
					$s['dynamic'][] = array( 'path' => "$path:$k", 'widget' => $name, 'tag' => $v );
				}
			}
			switch ( $name ) {
				case 'heading':
					$s['headings'][] = array( 'level' => isset( $set['tag'] ) ? $set['tag'] : 'h3', 'text' => wbc_text( isset( $set['text'] ) ? $set['text'] : '' ), 'path' => "$path:text", 'source' => 'bricks heading' );
					break;
				case 'text':
				case 'text-basic':
				case 'rich-text':
					wbc_add_text( isset( $set['text'] ) ? $set['text'] : '', "$path:text", $s );
					break;
				case 'image':
					$img           = isset( $set['image'] ) ? (array) $set['image'] : array();
					$aid           = ! empty( $img['id'] ) ? (int) $img['id'] : null;
					$s['images'][] = array( 'src' => isset( $img['url'] ) ? $img['url'] : '', 'alt' => isset( $set['altText'] ) ? $set['altText'] : ( $aid ? get_post_meta( $aid, '_wp_attachment_image_alt', true ) : null ), 'attachment_id' => $aid, 'path' => "$path:image" );
					break;
				case 'accordion':
				case 'accordion-nested':
					foreach ( (array) ( isset( $set['accordions'] ) ? $set['accordions'] : array() ) as $j => $acc ) {
						$s['faq'][] = array( 'q' => wbc_text( isset( $acc['title'] ) ? $acc['title'] : '' ), 'a' => wbc_text( isset( $acc['content'] ) ? $acc['content'] : '' ), 'path' => "$path:accordions[$j]" );
					}
					break;
				case 'button':
					if ( ! empty( $set['link']['url'] ) ) {
						$host         = wp_parse_url( $set['link']['url'], PHP_URL_HOST );
						$s['links'][] = array( 'href' => $set['link']['url'], 'text' => wbc_text( isset( $set['text'] ) ? $set['text'] : '' ), 'internal' => ! $host || $host === wbc_home_host(), 'path' => "$path:link" );
					}
					break;
			}
		}
	}
}

function wbc_divi4_extract( $content, &$s ) {
	if ( preg_match_all( '/\[et_pb_heading\b([^\]]*)\]/', $content, $m, PREG_SET_ORDER ) ) {
		foreach ( $m as $i => $h ) {
			$atts            = shortcode_parse_atts( $h[1] );
			$s['headings'][] = array( 'level' => isset( $atts['title_level'] ) ? $atts['title_level'] : 'h1', 'text' => wbc_text( isset( $atts['title'] ) ? $atts['title'] : '' ), 'path' => "et_pb_heading[$i]", 'source' => 'divi heading module' );
		}
	}
	if ( preg_match_all( '/\[et_pb_text\b[^\]]*\](.*?)\[\/et_pb_text\]/s', $content, $m ) ) {
		foreach ( $m[1] as $i => $html ) {
			wbc_add_text( $html, "et_pb_text[$i]", $s );
		}
	}
	if ( preg_match_all( '/\[et_pb_(?:accordion_item|toggle)\b([^\]]*)\](.*?)\[\/et_pb_(?:accordion_item|toggle)\]/s', $content, $m, PREG_SET_ORDER ) ) {
		foreach ( $m as $i => $t ) {
			$atts       = shortcode_parse_atts( $t[1] );
			$s['faq'][] = array( 'q' => wbc_text( isset( $atts['title'] ) ? $atts['title'] : '' ), 'a' => wbc_text( $t[2] ), 'path' => "et_pb_accordion_item[$i]" );
		}
	}
	if ( preg_match_all( '/\[et_pb_image\b([^\]]*)\]/', $content, $m ) ) {
		foreach ( $m[1] as $i => $a ) {
			$atts          = shortcode_parse_atts( $a );
			$s['images'][] = array( 'src' => isset( $atts['src'] ) ? $atts['src'] : '', 'alt' => isset( $atts['alt'] ) ? $atts['alt'] : null, 'attachment_id' => null, 'path' => "et_pb_image[$i]" );
		}
	}
}

/** Divi 5: collect HTML/text values from divi/* block attributes (Docs-only format). */
function wbc_divi5_walk( $blocks, $prefix, &$s ) {
	foreach ( $blocks as $i => $b ) {
		if ( empty( $b['blockName'] ) ) {
			continue;
		}
		$path = $prefix . '/' . $b['blockName'] . "[$i]";
		$name = $b['blockName'];
		$vals = array();
		array_walk_recursive(
			$b['attrs'],
			function ( $v, $k ) use ( &$vals ) {
				if ( is_string( $v ) && '' !== trim( $v ) && ( 'value' === $k || 'desktop' === $k ) && ! preg_match( '/^(#|rgba?\(|\d+(px|em|%)?$|on|off|true|false)$/i', $v ) ) {
					$vals[] = $v;
				}
			}
		);
		if ( 'divi/heading' === $name ) {
			$level = 'unknown';
			array_walk_recursive(
				$b['attrs'],
				function ( $v, $k ) use ( &$level ) {
					if ( 'headingLevel' === $k && is_string( $v ) ) {
						$level = $v;
					}
				}
			);
			$s['headings'][] = array( 'level' => $level, 'text' => wbc_text( isset( $vals[0] ) ? $vals[0] : '' ), 'path' => $path, 'source' => 'divi 5 heading' );
		} elseif ( in_array( $name, array( 'divi/text', 'divi/accordion-item', 'divi/toggle' ), true ) ) {
			foreach ( $vals as $v ) {
				wbc_add_text( $v, $path, $s );
			}
		}
		if ( ! empty( $b['innerBlocks'] ) ) {
			wbc_divi5_walk( $b['innerBlocks'], $path, $s );
		}
	}
}

function wbc_blocks_faq( $blocks, &$s ) {
	foreach ( $blocks as $b ) {
		$name = isset( $b['blockName'] ) ? $b['blockName'] : '';
		if ( 'core/details' === $name ) {
			preg_match( '#<summary[^>]*>(.*?)</summary>#is', $b['innerHTML'], $q );
			$a = '';
			foreach ( $b['innerBlocks'] as $ib ) {
				$a .= ' ' . $ib['innerHTML'];
			}
			$s['faq'][] = array( 'q' => wbc_text( isset( $q[1] ) ? $q[1] : '' ), 'a' => wbc_text( $a ), 'path' => 'core/details', 'source' => 'core details block' );
		} elseif ( in_array( $name, array( 'yoast/faq-block', 'rank-math/faq-block' ), true ) ) {
			$qs = isset( $b['attrs']['questions'] ) ? $b['attrs']['questions'] : array();
			foreach ( (array) $qs as $item ) {
				$q          = isset( $item['jsonQuestion'] ) ? $item['jsonQuestion'] : ( isset( $item['title'] ) ? $item['title'] : '' );
				$a          = isset( $item['jsonAnswer'] ) ? $item['jsonAnswer'] : ( isset( $item['content'] ) ? $item['content'] : '' );
				$s['faq'][] = array( 'q' => wbc_text( $q ), 'a' => wbc_text( $a ), 'path' => $name, 'source' => $name . ' (emits FAQPage schema)' );
			}
		}
		if ( ! empty( $b['innerBlocks'] ) ) {
			wbc_blocks_faq( $b['innerBlocks'], $s );
		}
	}
}

function wbc_extract( $post, $format ) {
	$s  = wbc_empty_structure();
	$id = $post->ID;
	switch ( $format ) {
		case 'elementor':
			$data = json_decode( get_post_meta( $id, '_elementor_data', true ), true );
			if ( ! is_array( $data ) ) {
				$s['error'] = '_elementor_data does not parse as JSON';
				break;
			}
			wbc_elementor_walk( $data, '', $s );
			break;
		case 'bricks':
			wbc_bricks_extract( $id, $s );
			break;
		case 'divi4':
			wbc_divi4_extract( $post->post_content, $s );
			break;
		case 'divi5':
		case 'divi-mixed':
			wbc_divi5_walk( parse_blocks( $post->post_content ), '', $s );
			if ( 'divi-mixed' === $format ) {
				wbc_divi4_extract( $post->post_content, $s );
			}
			break;
		case 'flatsome':
			if ( preg_match_all( '/\[title\b([^\]]*)\]/', $post->post_content, $m ) ) {
				foreach ( $m[1] as $i => $a ) {
					$atts            = shortcode_parse_atts( $a );
					$s['headings'][] = array( 'level' => isset( $atts['tag_name'] ) ? $atts['tag_name'] : 'h3', 'text' => wbc_text( isset( $atts['text'] ) ? $atts['text'] : '' ), 'path' => "title[$i]", 'source' => 'flatsome title shortcode' );
				}
			}
			wbc_add_text( preg_replace( '/\[[^\]]+\]/', ' ', $post->post_content ), 'post_content', $s );
			break;
		default:
			wbc_add_text( $post->post_content, 'post_content', $s );
			if ( 'blocks' === $format ) {
				wbc_blocks_faq( parse_blocks( $post->post_content ), $s );
			}
	}
	return $s;
}

// ---------------------------------------------------------------------------
// Edits
// ---------------------------------------------------------------------------

/** Text-bearing Elementor fields an edit may touch: [widget => [setting keys]], repeaters handled separately. */
function wbc_elementor_fields() {
	return array(
		'heading'     => array( 'title' ),
		'text-editor' => array( 'editor' ),
		'button'      => array( 'text' ),
	);
}

/** Collect every editable Elementor text slot as references into $data. */
function wbc_elementor_slots( &$elements, $prefix, &$slots ) {
	$fields = wbc_elementor_fields();
	foreach ( $elements as $i => &$el ) {
		$id   = isset( $el['id'] ) ? $el['id'] : $i;
		$path = $prefix . '/' . $id;
		$type = isset( $el['widgetType'] ) ? $el['widgetType'] : '';
		if ( isset( $fields[ $type ] ) ) {
			foreach ( $fields[ $type ] as $k ) {
				if ( isset( $el['settings'][ $k ] ) && is_string( $el['settings'][ $k ] ) && empty( $el['settings']['__dynamic__'][ $k ] ) ) {
					$slots[] = array( 'path' => "$path:$k", 'widget' => $type, 'ref' => &$el['settings'][ $k ], 'el' => &$el );
				}
			}
		}
		if ( in_array( $type, array( 'accordion', 'toggle' ), true ) && ! empty( $el['settings']['tabs'] ) ) {
			foreach ( $el['settings']['tabs'] as $j => &$tab ) {
				foreach ( array( 'tab_title', 'tab_content' ) as $k ) {
					if ( isset( $tab[ $k ] ) ) {
						$slots[] = array( 'path' => "$path:tabs[$j].$k", 'widget' => $type, 'ref' => &$tab[ $k ], 'el' => &$el );
					}
				}
			}
			unset( $tab );
		}
		if ( ! empty( $el['elements'] ) ) {
			wbc_elementor_slots( $el['elements'], $path, $slots );
		}
	}
	unset( $el );
}

/** Replace visible text in an HTML fragment, never inside tags or attributes. Returns [new, count]. */
function wbc_replace_visible( $html, $find, $replace ) {
	$parts = preg_split( '/(<[^>]*>|<!--.*?-->)/s', $html, -1, PREG_SPLIT_DELIM_CAPTURE );
	$count = 0;
	foreach ( $parts as $i => $p ) {
		if ( '' === $p || '<' === $p[0] ) {
			continue;
		}
		$n = substr_count( $p, $find );
		if ( $n ) {
			$parts[ $i ] = str_replace( $find, $replace, $p );
			$count      += $n;
		}
	}
	return array( implode( '', $parts ), $count );
}

/**
 * Wrap one visible occurrence of $find in an internal link. Text inside an existing <a>, a heading, or a button is not
 * eligible. Returns [new html, eligible match count]; the html is unchanged unless the count is exactly 1.
 */
function wbc_link_visible( $html, $find, $url ) {
	$parts = preg_split( '/(<[^>]*>|<!--.*?-->)/s', (string) $html, -1, PREG_SPLIT_DELIM_CAPTURE );
	$block = 0;
	$hits  = array();
	foreach ( $parts as $i => $p ) {
		if ( '' === $p ) {
			continue;
		}
		if ( '<' === $p[0] ) {
			if ( preg_match( '#^<(a|h[1-6]|button)\b#i', $p ) ) {
				$block++;
			} elseif ( preg_match( '#^</(a|h[1-6]|button)\s*>#i', $p ) ) {
				$block = max( 0, $block - 1 );
			}
			continue;
		}
		$n = substr_count( $p, $find );
		if ( $n && ! $block ) {
			$hits[] = array( $i, $n );
		}
	}
	$total = array_sum( array_column( $hits, 1 ) );
	if ( 1 === $total ) {
		$i           = $hits[0][0];
		$parts[ $i ] = preg_replace( '/' . preg_quote( $find, '/' ) . '/', '<a href="' . esc_url( $url ) . '">' . $find . '</a>', $parts[ $i ], 1 );
	}
	return array( implode( '', $parts ), $total );
}

function wbc_flatten( $a, $prefix = '' ) {
	$out = array();
	foreach ( (array) $a as $k => $v ) {
		$key = '' === $prefix ? (string) $k : "$prefix.$k";
		if ( is_array( $v ) ) {
			$out += wbc_flatten( $v, $key );
		} else {
			$out[ $key ] = $v;
		}
	}
	return $out;
}

function wbc_apply_edits_elementor( $data, $edits, &$rows ) {
	foreach ( $edits as $n => $e ) {
		$slots = array();
		wbc_elementor_slots( $data, '', $slots );
		$op = isset( $e['op'] ) ? $e['op'] : '';
		if ( 'replace_text' === $op ) {
			$hits = array();
			foreach ( $slots as $si => $slot ) {
				list( , $c ) = wbc_replace_visible( $slot['ref'], $e['find'], $e['replace'] );
				if ( $c ) {
					$hits[] = array( $si, $c );
				}
			}
			$total = array_sum( array_column( $hits, 1 ) );
			if ( 1 !== $total ) {
				return "edit $n: '" . $e['find'] . "' matched $total times in text fields (must be exactly 1)";
			}
			$slot          = &$slots[ $hits[0][0] ]['ref'];
			$before        = $slot;
			list( $slot ) = wbc_replace_visible( $slot, $e['find'], $e['replace'] );
			$rows[]        = array( 'edit' => $n, 'op' => $op, 'path' => $slots[ $hits[0][0] ]['path'], 'before' => $before, 'after' => $slot );
			unset( $slot );
		} elseif ( 'set_heading_level' === $op ) {
			$hits = array();
			foreach ( $slots as $si => $slot ) {
				if ( 'heading' === $slot['widget'] && wbc_text( $slot['ref'] ) === trim( $e['find'] ) ) {
					$hits[] = $si;
				}
			}
			if ( 1 !== count( $hits ) ) {
				return "edit $n: heading '" . $e['find'] . "' matched " . count( $hits ) . ' heading widgets (must be exactly 1)';
			}
			$el     = &$slots[ $hits[0] ]['el'];
			$before = isset( $el['settings']['header_size'] ) ? $el['settings']['header_size'] : 'h2';
			$el['settings']['header_size'] = $e['level'];
			$rows[] = array( 'edit' => $n, 'op' => $op, 'path' => str_replace( ':title', ':header_size', $slots[ $hits[0] ]['path'] ), 'before' => $before, 'after' => $e['level'] );
			unset( $el );
		} elseif ( 'add_link' === $op ) {
			$hits = array();
			foreach ( $slots as $si => $slot ) {
				if ( ! in_array( $slot['widget'], array( 'text-editor', 'accordion', 'toggle' ), true ) || preg_match( '/tab_title$/', $slot['path'] ) ) {
					continue;
				}
				list( , $c ) = wbc_link_visible( $slot['ref'], $e['find'], $e['url'] );
				if ( $c ) {
					$hits[] = array( $si, $c );
				}
			}
			$total = array_sum( array_column( $hits, 1 ) );
			if ( 1 !== $total ) {
				return "edit $n: '" . $e['find'] . "' matched $total times in unlinked body text (must be exactly 1)";
			}
			$slot          = &$slots[ $hits[0][0] ]['ref'];
			list( $slot ) = wbc_link_visible( $slot, $e['find'], $e['url'] );
			$rows[]        = array( 'edit' => $n, 'op' => $op, 'path' => $slots[ $hits[0][0] ]['path'], 'before' => $e['find'], 'after' => '<a href="' . $e['url'] . '">' . $e['find'] . '</a>' );
			unset( $slot );
		}
	}
	return $data;
}

function wbc_apply_edits_content( $content, $format, $edits, &$rows ) {
	foreach ( $edits as $n => $e ) {
		$op = isset( $e['op'] ) ? $e['op'] : '';
		if ( 'replace_text' === $op ) {
			list( $new, $c ) = wbc_replace_visible( $content, $e['find'], $e['replace'] );
			if ( 1 !== $c ) {
				return "edit $n: '" . $e['find'] . "' matched $c times in visible text (must be exactly 1)";
			}
			$rows[]  = array( 'edit' => $n, 'op' => $op, 'path' => 'post_content', 'before' => $e['find'], 'after' => $e['replace'] );
			$content = $new;
		} elseif ( 'add_link' === $op ) {
			list( $new, $c ) = wbc_link_visible( $content, $e['find'], $e['url'] );
			if ( 1 !== $c ) {
				return "edit $n: '" . $e['find'] . "' matched $c times in unlinked body text (must be exactly 1)";
			}
			$rows[]  = array( 'edit' => $n, 'op' => $op, 'path' => 'post_content', 'before' => $e['find'], 'after' => '<a href="' . $e['url'] . '">' . $e['find'] . '</a>' );
			$content = $new;
		} elseif ( 'set_heading_level' === $op ) {
			$lvl = (int) substr( $e['level'], 1 );
			if ( ! preg_match_all( '#<h([1-6])(\b[^>]*)>(.*?)</h\1>#is', $content, $m, PREG_SET_ORDER | PREG_OFFSET_CAPTURE ) ) {
				return "edit $n: no headings in content";
			}
			$hits = array_values( array_filter( $m, function ( $h ) use ( $e ) {
				return wbc_text( $h[3][0] ) === trim( $e['find'] );
			} ) );
			if ( 1 !== count( $hits ) ) {
				return "edit $n: heading '" . $e['find'] . "' matched " . count( $hits ) . ' times (must be exactly 1)';
			}
			$h      = $hits[0];
			$old    = (int) $h[1][0];
			$markup = '<h' . $lvl . $h[2][0] . '>' . $h[3][0] . '</h' . $lvl . '>';
			$start  = $h[0][1];
			$len    = strlen( $h[0][0] );
			if ( 'blocks' === $format ) {
				// Keep the block comment in step: core/heading stores "level" (absent = 2).
				$before_part = substr( $content, 0, $start );
				$cpos        = strrpos( $before_part, '<!-- wp:heading' );
				if ( false === $cpos ) {
					return "edit $n: heading is not inside a core/heading block";
				}
				$cend    = strpos( $content, '-->', $cpos ) + 3;
				$comment = substr( $content, $cpos, $cend - $cpos );
				preg_match( '/<!-- wp:heading\s*(\{.*\})?\s*-->/s', $comment, $cm );
				$attrs = isset( $cm[1] ) ? json_decode( $cm[1], true ) : array();
				if ( 2 === $lvl ) {
					unset( $attrs['level'] );
				} else {
					$attrs['level'] = $lvl;
				}
				$newc    = '<!-- wp:heading' . ( $attrs ? ' ' . wp_json_encode( $attrs, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) : '' ) . ' -->';
				$content = substr( $content, 0, $start ) . $markup . substr( $content, $start + $len );
				$content = substr( $content, 0, $cpos ) . $newc . substr( $content, $cend );
			} else {
				$content = substr( $content, 0, $start ) . $markup . substr( $content, $start + $len );
			}
			$rows[] = array( 'edit' => $n, 'op' => $op, 'path' => 'post_content', 'before' => "h$old " . wbc_text( $h[3][0] ), 'after' => 'h' . $lvl . ' ' . wbc_text( $h[3][0] ) );
		} elseif ( 'set_inline_alt' === $op ) {
			preg_match_all( '#<img\b[^>]*>#i', $content, $m, PREG_OFFSET_CAPTURE );
			$hits = array_values( array_filter( $m[0], function ( $img ) use ( $e ) {
				return preg_match( '#\ssrc=["\'][^"\']*' . preg_quote( $e['src'], '#' ) . '#i', $img[0] );
			} ) );
			if ( 1 !== count( $hits ) ) {
				return "edit $n: src '" . $e['src'] . "' matched " . count( $hits ) . ' images (must be exactly 1)';
			}
			list( $tag, $pos ) = $hits[0];
			$old               = preg_match( '#\salt=(["\'])(.*?)\1#i', $tag, $am ) ? html_entity_decode( $am[2], ENT_QUOTES ) : null;
			$attr              = ' alt="' . esc_attr( $e['alt'] ) . '"';
			$new_tag           = null === $old ? preg_replace( '#^<img\b#i', '<img' . $attr, $tag ) : preg_replace( '#\salt=(["\']).*?\1#i', $attr, $tag, 1 );
			$content           = substr( $content, 0, $pos ) . $new_tag . substr( $content, $pos + strlen( $tag ) );
			$rows[]            = array( 'edit' => $n, 'op' => $op, 'path' => 'post_content img ' . $e['src'], 'before' => $old, 'after' => $e['alt'] );
		}
	}
	return $content;
}

/** Text-only dry run for formats v1 does not write. Counts visible-text matches in the stored representation. */
function wbc_dry_run_readonly( $post, $format, $edits, &$rows ) {
	$hay = 'bricks' === $format ? wp_json_encode( get_post_meta( $post->ID, '_bricks_page_content_2', true ), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) : $post->post_content;
	foreach ( $edits as $n => $e ) {
		if ( 'set_alt' === ( isset( $e['op'] ) ? $e['op'] : '' ) ) {
			continue;
		}
		$c      = substr_count( (string) $hay, (string) $e['find'] );
		$rows[] = array( 'edit' => $n, 'op' => $e['op'], 'path' => $format, 'matches' => $c, 'before' => $e['find'], 'after' => isset( $e['replace'] ) ? $e['replace'] : ( isset( $e['level'] ) ? $e['level'] : ( isset( $e['url'] ) ? 'link to ' . $e['url'] : null ) ), 'note' => 1 === $c ? 'Would match once. Apply in the builder UI.' : "Matches $c times; make the find text more specific." );
	}
}

/** Load JSON from a file on the WordPress host, b64:<base64>, or json:<inline>. */
function wbc_load_edits( $arg ) {
	if ( 0 === strpos( $arg, 'b64:' ) ) {
		$json = base64_decode( substr( $arg, 4 ), true );
	} elseif ( 0 === strpos( $arg, 'json:' ) ) {
		$json = substr( $arg, 5 );
	} elseif ( is_readable( $arg ) ) {
		$json = file_get_contents( $arg );
	} else {
		return null;
	}
	$e = json_decode( (string) $json, true );
	return is_array( $e ) ? $e : null;
}

function wbc_validate_edits( $edits ) {
	foreach ( $edits as $n => $e ) {
		$op = isset( $e['op'] ) ? $e['op'] : '';
		if ( 'replace_text' === $op ) {
			if ( ! isset( $e['find'], $e['replace'] ) || '' === $e['find'] || preg_match( '/[<>\[\]]/', $e['find'] . $e['replace'] ) ) {
				return "edit $n: replace_text needs non-empty find and replace without markup or shortcode brackets";
			}
		} elseif ( 'set_heading_level' === $op ) {
			if ( ! isset( $e['find'], $e['level'] ) || ! preg_match( '/^h[1-6]$/', $e['level'] ) ) {
				return "edit $n: set_heading_level needs find and level h1-h6";
			}
		} elseif ( 'set_alt' === $op ) {
			if ( empty( $e['attachment_id'] ) || ! isset( $e['alt'] ) || 'attachment' !== get_post_type( (int) $e['attachment_id'] ) ) {
				return "edit $n: set_alt needs an existing attachment_id and alt";
			}
		} elseif ( 'set_inline_alt' === $op ) {
			if ( empty( $e['src'] ) || ! isset( $e['alt'] ) || preg_match( '/[<>"]/', $e['src'] . $e['alt'] ) ) {
				return "edit $n: set_inline_alt needs src and alt without < > or double quotes";
			}
		} elseif ( 'add_link' === $op ) {
			$host = isset( $e['url'] ) ? wp_parse_url( $e['url'], PHP_URL_HOST ) : null;
			if ( empty( $e['find'] ) || preg_match( '/[<>\[\]]/', $e['find'] ) || ! preg_match( '#^https?://#', (string) $e['url'] ) || preg_match( '/["\'<>\s]/', $e['url'] ) || $host !== wbc_home_host() ) {
				return "edit $n: add_link needs find (plain text) and an absolute url on this site (" . wbc_home_host() . ')';
			}
		} else {
			return "edit $n: unknown op '$op' (replace_text, set_heading_level, set_alt, set_inline_alt, add_link)";
		}
	}
	return null;
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

$a     = isset( $args ) ? array_values( (array) $args ) : array();
$cmd   = isset( $a[0] ) ? $a[0] : '';
$id    = isset( $a[1] ) ? (int) $a[1] : 0;
$apply = in_array( 'apply', $a, true );
$post  = $id ? get_post( $id ) : null;

if ( ! in_array( $cmd, array( 'extract', 'edit', 'rollback' ), true ) || ! $post ) {
	wbc_out( array( 'error' => 'usage: extract <id> | edit <id> <edits> [apply] | rollback <id> <rollback data> [apply]' ), 1 );
}

$format = wbc_format( $post );

if ( 'extract' === $cmd ) {
	$s                = wbc_extract( $post, $format );
	list( $w, $why )  = wbc_writable( $format, $s );
	$words            = array_sum( array_column( $s['text'], 'words' ) );
	foreach ( $s['headings'] as $h ) {
		$words += str_word_count( $h['text'] );
	}
	foreach ( $s['faq'] as $f ) {
		$words += str_word_count( $f['q'] . ' ' . $f['a'] );
	}
	$atomic           = ! empty( $s['atomic'] );
	unset( $s['atomic'] );
	wbc_out(
		array_merge(
			array(
				'post'       => $id,
				'type'       => $post->post_type,
				'title'      => $post->post_title,
				'format'     => $format,
				'atomic'     => $atomic,
				'writable'   => $w,
				'why_not'    => $why,
				'word_count' => $words,
				'note'       => 'Stored structure. The theme usually prints the post title as the H1 outside this content; check the rendered page (fetch.py) for the full heading outline.',
			),
			$s
		)
	);
	return;
}

if ( 'rollback' === $cmd ) {
	$data = isset( $a[2] ) ? wbc_load_edits( $a[2] ) : null;
	if ( ! $data || ! isset( $data['post'] ) || (int) $data['post'] !== $id ) {
		wbc_out( array( 'error' => 'rollback data missing or for another post' ), 1 );
	}
	if ( ! $apply ) {
		wbc_out( array( 'mode' => 'dry-run', 'post' => $id, 'format' => $data['format'], 'restores' => array_keys( array_diff_key( $data, array_flip( array( 'post', 'format' ) ) ) ), 'note' => 'Re-run with apply to restore.' ) );
		return;
	}
	if ( isset( $data['elementor_data'] ) ) {
		$els = json_decode( $data['elementor_data'], true );
		if ( ! is_array( $els ) || ! get_current_user_id() ) {
			wbc_out( array( 'error' => 'Elementor rollback needs valid data and --user=<admin>' ), 1 );
		}
		\Elementor\Plugin::$instance->documents->get( $id, false )->save( array( 'elements' => $els ) );
	}
	if ( isset( $data['post_content'] ) ) {
		wp_update_post( array( 'ID' => $id, 'post_content' => wp_slash( $data['post_content'] ) ) );
	}
	foreach ( isset( $data['alts'] ) ? (array) $data['alts'] : array() as $aid => $alt ) {
		update_post_meta( (int) $aid, '_wp_attachment_image_alt', wp_slash( $alt ) );
	}
	wbc_out( array( 'mode' => 'applied', 'post' => $id, 'restored' => true ) );
	return;
}

// edit
$edits = isset( $a[2] ) ? wbc_load_edits( $a[2] ) : null;
if ( ! $edits || ! wp_is_numeric_array( $edits ) ) {
	wbc_out( array( 'error' => 'edits must be a JSON array, given as a file path on the WordPress host, b64:<base64 JSON>, or json:<JSON>' ), 1 );
}
if ( $err = wbc_validate_edits( $edits ) ) {
	wbc_out( array( 'error' => $err ), 1 );
}

$rows     = array();
$alt_rows = array();
foreach ( $edits as $n => $e ) {
	if ( 'set_alt' === $e['op'] ) {
		$aid        = (int) $e['attachment_id'];
		$alt_rows[] = array( 'edit' => $n, 'op' => 'set_alt', 'path' => "attachment $aid _wp_attachment_image_alt", 'before' => (string) get_post_meta( $aid, '_wp_attachment_image_alt', true ), 'after' => $e['alt'], 'note' => 'Media library alt: applies wherever the builder reads alt from the attachment.' );
	}
}
$text_edits = array_values( array_filter( $edits, function ( $e ) {
	return 'set_alt' !== $e['op'];
} ) );

$s               = wbc_extract( $post, $format );
list( $w, $why ) = wbc_writable( $format, $s );

// Attachment alt is media-library data, not builder data, so set_alt-only batches apply on any format.
if ( ! $w && ( ! $apply || $text_edits ) ) {
	wbc_dry_run_readonly( $post, $format, $text_edits, $rows );
	wbc_out( array( 'mode' => 'dry-run', 'post' => $id, 'format' => $format, 'writable' => false, 'why_not' => $why, 'rows' => array_merge( $rows, $alt_rows ), 'note' => $alt_rows ? 'Attachment alt edits can still be applied on their own: re-run with only set_alt edits and apply.' : null ), $apply ? 4 : 0 );
	return;
}

$new_data = null;
$new_body = null;
if ( 'elementor' === $format && array_filter( $text_edits, function ( $e ) {
	return 'set_inline_alt' === $e['op'];
} ) ) {
	wbc_out( array( 'error' => 'set_inline_alt is for blocks and classic content. On Elementor, set the attachment alt (set_alt); image widgets with an attachment read alt from it.' ), 1 );
}
if ( $text_edits && 'elementor' === $format ) {
	$data = json_decode( get_post_meta( $id, '_elementor_data', true ), true );
	$res  = wbc_apply_edits_elementor( $data, $text_edits, $rows );
	if ( is_string( $res ) ) {
		wbc_out( array( 'error' => $res ), 1 );
	}
	// Round-trip and scope checks: same element tree, only targeted fields changed.
	$enc = wp_json_encode( $res );
	if ( ! is_array( json_decode( $enc, true ) ) ) {
		wbc_out( array( 'error' => 'edited Elementor data does not round-trip as JSON' ), 1 );
	}
	$fa    = wbc_flatten( $data );
	$fb    = wbc_flatten( $res );
	$added = array_filter( array_keys( array_diff_key( $fb, $fa ) ), function ( $k ) {
		return ! preg_match( '/\.settings\.header_size$/', $k );
	} );
	if ( array_diff_key( $fa, $fb ) || $added ) {
		wbc_out( array( 'error' => 'edit changed the element structure; refusing' ), 1 );
	}
	$new_data = $res;
} elseif ( $text_edits ) {
	$res = wbc_apply_edits_content( $post->post_content, $format, $text_edits, $rows );
	if ( is_string( $res ) && 0 === strpos( $res, 'edit ' ) ) {
		wbc_out( array( 'error' => $res ), 1 );
	}
	if ( 'blocks' === $format && count( parse_blocks( $res ) ) !== count( parse_blocks( $post->post_content ) ) ) {
		wbc_out( array( 'error' => 'edit changed the block structure; refusing' ), 1 );
	}
	$new_body = $res;
}

if ( ! $apply ) {
	wbc_out( array( 'mode' => 'dry-run', 'post' => $id, 'format' => $format, 'writable' => true, 'rows' => array_merge( $rows, $alt_rows ), 'note' => 'Nothing written. Re-run with apply after approval (Elementor needs --user=<admin>).' ) );
	return;
}

// Apply.
$rollback_data = array( 'post' => $id, 'format' => $format );
if ( null !== $new_data ) {
	if ( ! get_current_user_id() ) {
		wbc_out( array( 'error' => 'Elementor saves need a user: add --user=<admin login>' ), 1 );
	}
	$rollback_data['elementor_data'] = get_post_meta( $id, '_elementor_data', true );
	\Elementor\Plugin::$instance->documents->get( $id, false )->save( array( 'elements' => $new_data ) );
	if ( class_exists( '\Elementor\Core\Files\CSS\Post' ) ) {
		\Elementor\Core\Files\CSS\Post::create( $id )->delete();
	}
} elseif ( null !== $new_body ) {
	$rollback_data['post_content'] = $post->post_content;
	$r                             = wp_update_post( array( 'ID' => $id, 'post_content' => wp_slash( $new_body ) ), true );
	if ( is_wp_error( $r ) ) {
		wbc_out( array( 'error' => $r->get_error_message() ), 1 );
	}
}
foreach ( $edits as $e ) {
	if ( 'set_alt' === $e['op'] ) {
		$aid                              = (int) $e['attachment_id'];
		$rollback_data['alts'][ $aid ]    = (string) get_post_meta( $aid, '_wp_attachment_image_alt', true );
		update_post_meta( $aid, '_wp_attachment_image_alt', wp_slash( sanitize_text_field( $e['alt'] ) ) );
	}
}
clean_post_cache( $id );

// Read back.
$after = wbc_extract( get_post( $id ), $format );
$hay   = array();
foreach ( array( 'headings', 'text' ) as $k ) {
	$hay = array_merge( $hay, array_column( $after[ $k ], 'text' ) );
}
foreach ( $after['faq'] as $f ) {
	$hay[] = $f['q'];
	$hay[] = $f['a'];
}
$hay    = implode( "\n", $hay );
$checks = array();
foreach ( $edits as $n => $e ) {
	if ( 'replace_text' === $e['op'] ) {
		$ok = false !== strpos( $hay, wbc_text( $e['replace'] ) );
	} elseif ( 'add_link' === $e['op'] ) {
		$ok = (bool) array_filter( $after['links'], function ( $l ) use ( $e ) {
			return untrailingslashit( $l['href'] ) === untrailingslashit( $e['url'] ) && $l['text'] === wbc_text( $e['find'] );
		} );
	} elseif ( 'set_inline_alt' === $e['op'] ) {
		$ok = (bool) array_filter( $after['images'], function ( $i ) use ( $e ) {
			return false !== stripos( $i['src'], $e['src'] ) && $i['alt'] === $e['alt'];
		} );
	} elseif ( 'set_heading_level' === $e['op'] ) {
		$ok = (bool) array_filter( $after['headings'], function ( $h ) use ( $e ) {
			return $h['text'] === trim( $e['find'] ) && $h['level'] === $e['level'];
		} );
	} else {
		$ok = get_post_meta( (int) $e['attachment_id'], '_wp_attachment_image_alt', true ) === sanitize_text_field( $e['alt'] );
	}
	$checks[] = array( 'edit' => $n, 'op' => $e['op'], 'stored' => $ok ? 'verified' : 'mismatch' );
}
wbc_out(
	array(
		'mode'          => 'applied',
		'post'          => $id,
		'format'        => $format,
		'rows'          => array_merge( $rows, $alt_rows ),
		'readback'      => $checks,
		'next'          => 'Re-fetch the URL (fetch.py) and clear page caches. Elementor CSS for this post is regenerated on the next view.',
		'rollback'      => "Save rollback_data to .wp-seo-geo/rollback-<host>-$id-<time>.json, then: wp eval-file builder_content.php rollback $id <file or b64:...> apply" . ( 'elementor' === $format ? ' --user=<admin>' : '' ),
		'rollback_data' => $rollback_data,
	)
);
