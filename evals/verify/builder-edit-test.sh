#!/usr/bin/env zsh
# Exercise scripts/builder_content.php edit + rollback on the probe site fixtures.
# Run evals/verify/builder-fixtures.php first. Usage: evals/verify/builder-edit-test.sh
set -u
ROOT=${0:A:h:h:h}
SITE=$ROOT/evals/sites/probe
S=$ROOT/scripts/builder_content.php
BASE=http://127.0.0.1:8881
TMP=$(mktemp -d)
export WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
wpc() { wp --path=$SITE "$@" 2>/dev/null; }
res() { sed -n '/BEGIN WP-SEO-GEO RESULT/,/END WP-SEO-GEO RESULT/p' | sed '1d;$d'; }
b64() { printf '%s' "$1" | base64 | tr -d '\n'; }
summ() { python3 -c 'import json,sys; d=json.load(sys.stdin); print("   ", d.get("mode") or "", d.get("error") or "", [ (r.get("path"), r.get("before"), r.get("after"), r.get("matches")) for r in d.get("rows",[])][:4], d.get("readback",""), d.get("why_not") or "")'; }

ids=$(wpc eval-file $ROOT/evals/verify/builder-fixtures.php --user=admin | grep "^{\"blocks")
AID=$(echo $ids | python3 -c 'import json,sys; print(json.load(sys.stdin)["attachment"])')

run() { # id label edits-json url
  local id=$1 label=$2 edits=$3 url=$4
  echo "== $label (post $id)"
  wpc eval-file $S edit $id b64:$(b64 "$edits") | res | summ
  out=$(wpc eval-file $S edit $id b64:$(b64 "$edits") apply --user=admin | res)
  print -r -- "$out" | summ
  print -r -- "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); json.dump(d.get("rollback_data",{}), open(sys.argv[1],"w"))' $TMP/rb-$id.json
  [[ -n $url ]] && echo "    rendered:" $(curl -sL $BASE$url | grep -oE '<h[1-6][^>]*>[^<]*(Fixture|Directly|Changed|Renamed|Heading|H3)[^<]*' | sed -E 's/<(h[1-6])[^>]*>/\1 /' | tr '\n' '|')
  wpc eval-file $S rollback $id $TMP/rb-$id.json apply --user=admin | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("    rollback:", d.get("mode"), d.get("error",""))'
  [[ -n $url ]] && echo "    after rollback:" $(curl -sL $BASE$url | grep -oE '<h[1-6][^>]*>[^<]*(Fixture|Directly|Changed|Renamed|Heading|H3)[^<]*' | sed -E 's/<(h[1-6])[^>]*>/\1 /' | tr '\n' '|')
}

run 22 elementor '[{"op":"replace_text","find":"Edited Directly","replace":"Renamed By Script"},{"op":"set_heading_level","find":"Looks big but is H3","level":"h2"},{"op":"replace_text","find":"A probe is a test.","replace":"A probe is a changed test."}]' "/?page_id=22"
run 28 blocks '[{"op":"replace_text","find":"blue widgets","replace":"green widgets"},{"op":"set_heading_level","find":"Blocks Fixture Heading","level":"h2"},{"op":"set_alt","attachment_id":'$AID',"alt":"Fixture alt text"},{"op":"set_inline_alt","src":"wbf.jpg","alt":"Inline fixture alt"}]' /wbf-blocks/
run 29 classic '[{"op":"set_heading_level","find":"Classic Sub","level":"h2"},{"op":"replace_text","find":"More classic text.","replace":"Changed classic text."}]' /wbf-classic/

echo "== guards"
wpc eval-file $S edit 28 b64:$(b64 '[{"op":"replace_text","find":"Heading","replace":"X"}]') | res | summ
wpc eval-file $S edit 28 b64:$(b64 '[{"op":"replace_text","find":"wp-block-heading","replace":"x"}]') | res | summ
wpc eval-file $S edit 28 b64:$(b64 '[{"op":"replace_text","find":"<p>","replace":"x"}]') | res | summ
wpc eval-file $S edit 28 b64:$(b64 '[{"op":"delete_block","find":"x"}]') | res | summ
echo "== read-only formats"
wpc eval-file $S edit 30 b64:$(b64 '[{"op":"replace_text","find":"Bricks Second Heading","replace":"New"}]') apply --user=admin | res | summ
wpc eval-file $S edit 31 b64:$(b64 '[{"op":"set_heading_level","find":"Divi Inline H2","level":"h3"}]') | res | summ
wpc eval-file $S edit 31 b64:$(b64 '[{"op":"set_alt","attachment_id":'$AID',"alt":"Alt only"}]') apply --user=admin | res | summ
wpc post meta update $AID _wp_attachment_image_alt ''
rm -rf $TMP
