#!/usr/bin/env zsh
# add_link op in scripts/builder_content.php: blocks post (cf-widget-cleaning-guide) and Elementor page 22.
# Dry run, apply, read-back, rendered check, refusals, rollback. Needs core-fixtures.php and builder-fixtures.php.
set -u
ROOT=${0:A:h:h:h}
SITE=$ROOT/evals/sites/probe
S=$ROOT/scripts/builder_content.php
BASE=http://127.0.0.1:8881
export WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
wpc() { wp --path=$SITE --user=admin "$@" 2>/dev/null; }
res() { sed -n '/BEGIN WP-SEO-GEO RESULT/,/END WP-SEO-GEO RESULT/p' | sed '1d;$d'; }
GUIDE=$(wpc post list --post_type=post --name=cf-widget-cleaning-guide --field=ID | grep -E "^[0-9]+$")
CARE="$BASE/cf-orphan-widget-care/"

run() {  # id label edits-json
  local id=$1 label=$2 edits=$3 url=$4
  echo "== $label (post $id)"
  wpc eval-file $S edit $id "json:$edits" | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  dry-run:", d.get("mode"), d.get("error") or [(r["path"], r["after"]) for r in d["rows"]])'
  out=$(wpc eval-file $S edit $id "json:$edits" apply | res)
  print -r -- "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  apply:", d.get("mode"), d.get("error") or d["readback"])'
  echo "  rendered links to target:" $(curl -sL "$url" | grep -c "href=\"$CARE\"")
  rb=$(print -r -- "$out" | python3 -c 'import json,sys,base64; print("b64:"+base64.b64encode(json.dumps(json.load(sys.stdin)["rollback_data"]).encode()).decode())')
  wpc eval-file $S rollback $id $rb apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  rollback:", d.get("mode"), d.get("restored"))'
  echo "  rendered after rollback:" $(curl -sL "$url" | grep -c "href=\"$CARE\"")
}

run $GUIDE "blocks" '[{"op":"add_link","find":"Widget care between cleanings","url":"'$CARE'"}]' "$BASE/cf-widget-cleaning-guide/"
run 22 "elementor" '[{"op":"add_link","find":"body text","url":"'$CARE'"}]' "$BASE/?page_id=22"

echo "== refusals"
for e in '[{"op":"add_link","find":"widget","url":"'$CARE'"}]' \
         '[{"op":"add_link","find":"widget cleaning tips","url":"'$CARE'"}]' \
         '[{"op":"add_link","find":"What you need","url":"'$CARE'"}]' \
         '[{"op":"add_link","find":"Widget care between cleanings","url":"https://evil.example/x"}]' \
         '[{"op":"add_link","find":"<b>x</b>","url":"'$CARE'"}]'; do
  print -n "  $(print -r -- $e | cut -c1-70): "
  wpc eval-file $S edit $GUIDE "json:$e" | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("error","NOT REFUSED")[:90])'
done
