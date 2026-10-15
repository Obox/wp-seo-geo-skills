<?php
/**
 * Read and change the active SEO suite's robots.txt editor and llms.txt generator. One change set per run.
 *
 *   wp eval-file suite_settings.php get                          # editor and generator state, physical files
 *   wp eval-file suite_settings.php robots b64:<full robots.txt>  # dry run: before, after, diff
 *   wp eval-file suite_settings.php robots b64:<...> apply        # write, read back, print rollback
 *   wp eval-file suite_settings.php llms on|off [apply]          # suite llms.txt generator
 *
 * robots writes: Rank Math (general.robots_txt_content), Slim SEO (slim_seo robots_txt_*), SureRank
 * (surerank_robots_txt_content), AIOSEO (tools.robots rules, merged by AIOSEO with the core output).
 * Yoast, SEOPress free, SiteSEO, TSF, and no suite: refused with a hand-over note (their editors write a physical
 * file, are Pro-only, or do not exist).
 * llms writes: Rank Math (llms-txt module, virtual), Yoast (enable_llms_txt; Yoast writes a physical file),
 * AIOSEO (sitemap.llms.enable; AIOSEO writes a physical file).
 * Never creates, edits, or deletes a physical robots.txt or llms.txt itself. Refuses robots writes when a physical
 * robots.txt exists (it overrides every editor).
 */

if ( ! defined( 'ABSPATH' ) ) {
	fwrite( STDERR, "Run with: wp eval-file suite_settings.php ...\n" );
	exit( 1 );
}

function wss_out( $data, $code = 0 ) {
	echo "-----BEGIN WP-SEO-GEO RESULT-----\n" . wp_json_encode( $data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . "\n-----END WP-SEO-GEO RESULT-----\n";
	if ( $code ) {
		exit( $code );
	}
}

function wss_suites() {
	$map = array(
		'yoast'         => 'WPSEO_VERSION',
		'rankmath'      => 'RANK_MATH_VERSION',
		'aioseo'        => 'AIOSEO_VERSION',
		'seopress'      => 'SEOPRESS_VERSION',
		'siteseo'       => 'SITESEO_VERSION',
		'surerank'      => 'SURERANK_VERSION',
		'seo-framework' => 'THE_SEO_FRAMEWORK_VERSION',
		'slim-seo'      => 'SLIM_SEO_VER',
	);
	return array_keys( array_filter( $map, 'defined' ) );
}

/** Every place a suite or the web server might serve a physical file from. */
function wss_physical( $name ) {
	if ( ! function_exists( 'get_home_path' ) ) {
		require_once ABSPATH . 'wp-admin/includes/file.php';
	}
	$dirs = array_unique( array( trailingslashit( ABSPATH ), trailingslashit( get_home_path() ), trailingslashit( dirname( WP_CONTENT_DIR ) ) ) );
	$out  = array();
	foreach ( $dirs as $d ) {
		if ( file_exists( $d . $name ) ) {
			$out[] = array( 'path' => $d . $name, 'bytes' => filesize( $d . $name ), 'modified' => gmdate( 'c', filemtime( $d . $name ) ) );
		}
	}
	return $out;
}

function wss_aioseo_rules_to_text( $rules ) {
	$groups = array();
	foreach ( (array) $rules as $r ) {
		$r = is_string( $r ) ? json_decode( $r, true ) : $r;
		if ( is_array( $r ) && ! empty( $r['userAgent'] ) && ! empty( $r['directive'] ) ) {
			$groups[ $r['userAgent'] ][] = ucfirst( $r['directive'] ) . ': ' . ( isset( $r['fieldValue'] ) ? $r['fieldValue'] : '' );
		}
	}
	$txt = '';
	foreach ( $groups as $ua => $lines ) {
		$txt .= "User-agent: $ua\n" . implode( "\n", $lines ) . "\n\n";
	}
	return trim( $txt );
}

function wss_text_to_aioseo_rules( $text ) {
	$rules  = array();
	$agents = array();
	$in     = false;
	foreach ( preg_split( '/\R/', $text ) as $line ) {
		$line = trim( preg_replace( '/#.*$/', '', $line ) );
		if ( ! preg_match( '/^([A-Za-z-]+)\s*:\s*(.*)$/', $line, $m ) ) {
			continue;
		}
		$k = strtolower( $m[1] );
		if ( 'user-agent' === $k ) {
			$agents = $in ? array( $m[2] ) : array_merge( $agents, array( $m[2] ) );
			$in     = false;
		} elseif ( in_array( $k, array( 'allow', 'disallow' ), true ) ) {
			$in = true;
			foreach ( $agents as $ua ) {
				$rules[] = wp_json_encode( array( 'userAgent' => $ua, 'directive' => $k, 'fieldValue' => $m[2] ), JSON_UNESCAPED_SLASHES );
			}
		}
	}
	return $rules;
}

function wss_robots_state( $suite ) {
	switch ( $suite ) {
		case 'rankmath':
			$g = (array) get_option( 'rank-math-options-general', array() );
			return array( 'writable' => true, 'store' => 'rank-math-options-general[robots_txt_content]', 'mode' => 'replaces the virtual file when not empty', 'content' => (string) ( $g['robots_txt_content'] ?? '' ) );
		case 'slim-seo':
			$o = (array) get_option( 'slim_seo', array() );
			return array( 'writable' => true, 'store' => 'slim_seo[robots_txt_editable, robots_txt_content]', 'mode' => 'replaces the virtual file when editable', 'editable' => ! empty( $o['robots_txt_editable'] ), 'content' => (string) ( $o['robots_txt_content'] ?? '' ) );
		case 'surerank':
			return array( 'writable' => true, 'store' => 'surerank_robots_txt_content', 'mode' => 'replaces the virtual file when not empty', 'content' => (string) get_option( 'surerank_robots_txt_content', '' ) );
		case 'aioseo':
			return array( 'writable' => true, 'store' => 'aioseo_options tools.robots.{enable,rules}', 'mode' => 'rules merged into the core output, per user-agent', 'enabled' => (bool) aioseo()->options->tools->robots->enable, 'content' => wss_aioseo_rules_to_text( aioseo()->options->tools->robots->rules ) );
		case 'yoast':
			return array( 'writable' => false, 'reason' => 'Yoast\'s file editor writes a physical robots.txt. Hand the lines to the user and say it becomes a physical file that overrides every virtual rule.' );
		case 'seopress':
			return array( 'writable' => false, 'reason' => 'The SEOPress robots.txt editor is Pro. Hand the lines to the user.' );
		case 'siteseo':
			return array( 'writable' => false, 'reason' => 'SiteSEO editor storage is not verified. Hand the lines to the user for SiteSEO > robots.txt.' );
		case 'seo-framework':
			return array( 'writable' => false, 'reason' => 'TSF has no robots.txt editor. The lines need a robots_txt filter in a site plugin or child theme.' );
	}
	return array( 'writable' => false, 'reason' => 'No SEO suite editor. The lines need a robots_txt filter in a site plugin, or a physical file the user creates.' );
}

function wss_llms_state( $suite ) {
	switch ( $suite ) {
		case 'rankmath':
			$g = (array) get_option( 'rank-math-options-general', array() );
			return array(
				'supported' => true, 'serving' => 'virtual (rewrite ^llms\.txt$)',
				'enabled'   => \RankMath\Helper::is_module_active( 'llms-txt' ),
				'settings'  => array( 'post_types' => $g['llms_post_types'] ?? null, 'taxonomies' => $g['llms_taxonomies'] ?? null, 'limit' => $g['llms_limit'] ?? 50, 'extra_content' => isset( $g['llms_extra_content'] ) ? (bool) strlen( (string) $g['llms_extra_content'] ) : false ),
			);
		case 'yoast':
			$w = (array) get_option( 'wpseo', array() );
			return array( 'supported' => true, 'serving' => 'physical file written by Yoast at the home path when enabled (then weekly), removed when disabled', 'enabled' => ! empty( $w['enable_llms_txt'] ), 'settings' => array( 'selection_mode' => $w['llms_txt_selection_mode'] ?? null ) );
		case 'aioseo':
			$l = aioseo()->options->sitemap->llms;
			return array( 'supported' => true, 'serving' => 'physical file written by AIOSEO (Action Scheduler) next to wp-content, removed when disabled', 'enabled' => (bool) $l->enable, 'settings' => array( 'title' => $l->advancedSettings->title, 'description' => $l->advancedSettings->description, 'links_per_post_type' => $l->advancedSettings->linksPerPostTax ) );
		case 'siteseo':
			return array( 'supported' => false, 'reason' => 'SiteSEO llms.txt is Pro / not verified.' );
	}
	return array( 'supported' => false, 'reason' => 'This suite has no llms.txt generator. Use a dedicated plugin or a physical file the user uploads.' );
}

function wss_diff( $before, $after ) {
	$b = preg_split( '/\R/', trim( (string) $before ) );
	$a = preg_split( '/\R/', trim( (string) $after ) );
	$d = array();
	foreach ( array_diff( $b, $a ) as $l ) {
		$d[] = '- ' . $l;
	}
	foreach ( array_diff( $a, $b ) as $l ) {
		$d[] = '+ ' . $l;
	}
	return $d;
}

$a      = isset( $args ) ? array_values( (array) $args ) : array();
$cmd    = $a[0] ?? '';
$apply  = 'apply' === end( $a );
$suites = wss_suites();
$suite  = 1 === count( $suites ) ? $suites[0] : ( $suites ? 'conflict' : 'none' );

if ( 'get' === $cmd ) {
	wss_out(
		array(
			'suite'    => $suite,
			'suites'   => $suites,
			'robots'   => 'conflict' === $suite ? null : wss_robots_state( $suite ),
			'llms'     => 'conflict' === $suite ? null : wss_llms_state( $suite ),
			'physical' => array( 'robots.txt' => wss_physical( 'robots.txt' ), 'llms.txt' => wss_physical( 'llms.txt' ) ),
			'blog_public' => (int) get_option( 'blog_public' ),
		)
	);
	return;
}

if ( 'conflict' === $suite ) {
	wss_out( array( 'error' => 'More than one SEO suite is active (' . implode( ', ', $suites ) . '). Resolve that first.' ), 1 );
}

if ( 'robots' === $cmd ) {
	$raw = $a[1] ?? '';
	if ( 0 !== strpos( $raw, 'b64:' ) ) {
		wss_out( array( 'error' => 'usage: robots b64:<base64 full robots.txt> [apply]' ), 1 );
	}
	$new   = str_replace( "\r", '', (string) base64_decode( substr( $raw, 4 ) ) );
	$state = wss_robots_state( $suite );
	if ( empty( $state['writable'] ) ) {
		wss_out( array( 'error' => 'not writable here', 'suite' => $suite, 'reason' => $state['reason'], 'proposed' => $new ), 1 );
	}
	if ( wss_physical( 'robots.txt' ) ) {
		wss_out( array( 'error' => 'A physical robots.txt exists and overrides the suite editor. Do not write the editor; hand the change to the user for the physical file.', 'physical' => wss_physical( 'robots.txt' ) ), 1 );
	}
	$before = $state['content'];
	$after  = 'aioseo' === $suite ? wss_aioseo_rules_to_text( wss_text_to_aioseo_rules( $new ) ) : trim( $new );
	$out    = array( 'suite' => $suite, 'store' => $state['store'], 'mode' => $state['mode'], 'before' => $before, 'after' => $after, 'diff' => wss_diff( $before, $after ), 'applied' => false );
	if ( 'aioseo' === $suite ) {
		$out['note'] = 'AIOSEO keeps Allow/Disallow per user-agent and merges them with the core output; Sitemap and other lines are not stored.';
	}
	if ( $apply ) {
		if ( 'rankmath' === $suite ) {
			$g                       = (array) get_option( 'rank-math-options-general', array() );
			$g['robots_txt_content'] = $after;
			update_option( 'rank-math-options-general', $g );
		} elseif ( 'slim-seo' === $suite ) {
			$o                        = (array) get_option( 'slim_seo', array() );
			$o['robots_txt_editable'] = '' === $after ? 0 : 1;
			$o['robots_txt_content']  = $after;
			update_option( 'slim_seo', $o );
		} elseif ( 'surerank' === $suite ) {
			update_option( 'surerank_robots_txt_content', sanitize_textarea_field( $after ) );
		} elseif ( 'aioseo' === $suite ) {
			$rules = wss_text_to_aioseo_rules( $new );
			aioseo()->options->tools->robots->enable = ! empty( $rules ) || ! empty( $state['enabled'] );
			aioseo()->options->tools->robots->rules  = $rules;
		}
		$out['applied']  = true;
		$out['rollback'] = 'robots b64:' . base64_encode( $before ) . ' apply';
		$out['verify']   = 'Run `get` in a new process and fetch /robots.txt; the served file must match `after`.';
		if ( 'aioseo' === $suite && empty( $state['enabled'] ) ) {
			$out['rollback_note'] = 'AIOSEO custom rules were disabled before; rolling back to an empty rule set leaves them enabled but empty, which serves the core output.';
		}
	}
	wss_out( $out );
	return;
}

if ( 'llms' === $cmd ) {
	$want  = $a[1] ?? '';
	$state = wss_llms_state( $suite );
	if ( ! in_array( $want, array( 'on', 'off' ), true ) ) {
		wss_out( array( 'error' => 'usage: llms on|off [apply]' ), 1 );
	}
	if ( empty( $state['supported'] ) ) {
		wss_out( array( 'error' => 'no suite generator', 'suite' => $suite, 'reason' => $state['reason'] ), 1 );
	}
	$on  = 'on' === $want;
	$out = array( 'suite' => $suite, 'serving' => $state['serving'], 'before' => $state['enabled'], 'after' => $on, 'applied' => false, 'physical_llms_txt' => wss_physical( 'llms.txt' ) );
	if ( $on && 'rankmath' === $suite && wss_physical( 'llms.txt' ) ) {
		$out['warning'] = 'A physical llms.txt exists; most web servers serve it before WordPress, so the Rank Math version would not be seen.';
	}
	if ( in_array( $suite, array( 'yoast', 'aioseo' ), true ) ) {
		$out['warning'] = ( $out['warning'] ?? '' ) . ( $on ? 'This suite writes a physical llms.txt itself; an existing hand-made file may be overwritten by the suite. Confirm with the user first.' : 'Disabling makes the suite delete the llms.txt file it wrote.' );
	}
	if ( $apply && $state['enabled'] !== $on ) {
		if ( 'rankmath' === $suite ) {
			\RankMath\Helper::update_modules( array( 'llms-txt' => $on ? 'on' : 'off' ) );
			do_action( 'rank_math/module_changed', 'llms-txt', $on ? 'on' : 'off' );
			delete_option( 'rewrite_rules' );
		} elseif ( 'yoast' === $suite ) {
			$w                    = (array) get_option( 'wpseo', array() );
			$w['enable_llms_txt'] = $on;
			update_option( 'wpseo', $w );
		} elseif ( 'aioseo' === $suite ) {
			aioseo()->options->sitemap->llms->enable = $on;
		}
		$out['applied']  = true;
		$out['rollback'] = 'llms ' . ( $state['enabled'] ? 'on' : 'off' ) . ' apply';
		$out['verify']   = 'Run `get` in a new process and fetch /llms.txt (Yoast writes the file at once; AIOSEO on its next Action Scheduler run).';
	}
	wss_out( $out );
	return;
}

wss_out( array( 'error' => 'usage: get | robots b64:<text> [apply] | llms on|off [apply]' ), 1 );
