#!/usr/bin/env zsh
# scripts/migration_check.php: Yoast -> Rank Math switch with planted gaps. Needs core-fixtures.php and woo-fixtures.php.
# Plants Yoast values, switches to Rank Math, adds an imported title with Yoast variables, runs summary + compare,
# then clears every planted value and leaves WooCommerce + Rank Math + Elementor active.
set -u
ROOT=${0:A:h:h:h}
SITE=$ROOT/evals/sites/probe
M=$ROOT/scripts/seo_meta.php
export WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
wpc() { wp --path=$SITE --user=admin "$@" 2>/dev/null; }
res() { sed -n '/BEGIN WP-SEO-GEO RESULT/,/END WP-SEO-GEO RESULT/p' | sed '1d;$d'; }
id_of() { wpc post list --post_type=post --name=$1 --field=ID | grep -E "^[0-9]+$"; }
TIPS=$(id_of cf-widget-cleaning-tips); GUIDE=$(id_of cf-widget-cleaning-guide); CARE=$(id_of cf-orphan-widget-care)
CAT=$(wpc term list product_cat --slug=probe-widgets --field=term_id | grep -E "^[0-9]+$")
only() { wpc plugin deactivate --all --quiet; wpc plugin activate woocommerce "$@" --quiet; }
setm() { wpc eval-file $M set "$@" apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  ", d.get("error") or [r["field"] + ":" + r["stored"] for r in d.get("readback", [])])'; }

echo "== plant under Yoast"
only wordpress-seo
setm post $GUIDE 'title=%%title%% %%sep%% Widget Guide' 'description=Yoast description for the cleaning guide.' focus_keyword='widget cleaning'
setm post $CARE 'description=Orphan care Yoast description.' noindex=true
setm term $CAT 'description=Yoast category description for widgets.'

echo "== switch to Rank Math, plant one edited and one badly imported value"
only seo-by-rank-math
setm post $GUIDE 'description=Rank Math description for the guide.'
wpc post meta update $TIPS rank_math_title '%%title%% %%sep%% Imported' >/dev/null

echo "== summary"
wpc eval-file $ROOT/scripts/migration_check.php summary | res | python3 -c '
import json,sys; d=json.load(sys.stdin)
print("  active:", d["active"], "leftover_from:", d["leftover_from"])
print("  yoast:", d["suites"].get("yoast"))'

echo "== compare"
wpc eval-file $ROOT/scripts/migration_check.php compare | res | python3 -c '
import json,sys; d=json.load(sys.stdin)
print("  counts:", d["counts"])
for f in d["findings"]:
    print("  %-6s %-22s %s %-4s %-14s %s -> %s %s" % (f["severity"], f["code"], f["kind"], f["id"], f["field"], repr(f.get("source_value")), repr(f.get("active_value")), f.get("variables") or ""))'

echo "== refuses with two suites active"
wpc plugin activate wordpress-seo --quiet
wpc eval-file $ROOT/scripts/migration_check.php compare | res | python3 -c 'import json,sys; print("  ", json.load(sys.stdin).get("error", "NOT REFUSED"))'

echo "== cleanup"
only seo-by-rank-math
setm post $GUIDE 'description='
setm post $TIPS 'title='
only wordpress-seo
setm post $GUIDE 'title=' 'description=' 'focus_keyword='
setm post $CARE 'description=' noindex=default
setm term $CAT 'description='
only seo-by-rank-math elementor
wpc eval-file $ROOT/scripts/migration_check.php compare | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  after cleanup:", d["counts"])'
