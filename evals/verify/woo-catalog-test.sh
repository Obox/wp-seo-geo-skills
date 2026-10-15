#!/usr/bin/env zsh
# Exercise scripts/woo_catalog.php on the probe shop: catalog reads, per-suite indexation,
# and the two description writes (dry run, apply, read-back, rollback) plus refusals.
# Needs evals/verify/woo-fixtures.php to have run once.
# Usage: evals/verify/woo-catalog-test.sh [suite-slug ...]
set -u
ROOT=${0:A:h:h:h}
SITE=$ROOT/evals/sites/probe
SCRIPT=$ROOT/scripts/woo_catalog.php
BASE=http://127.0.0.1:8881
export WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
wpc() { wp --path=$SITE --user=admin "$@" 2>/dev/null; }
res() { sed -n '/BEGIN WP-SEO-GEO RESULT/,/END WP-SEO-GEO RESULT/p' | sed '1d;$d'; }

typeset -A PLUGIN=(
  yoast wordpress-seo rankmath seo-by-rank-math aioseo all-in-one-seo-pack siteseo siteseo
  surerank surerank seopress wp-seopress seo-framework autodescription slim-seo slim-seo
)
SUITES=("$@")
(( $#SUITES )) || SUITES=(none yoast rankmath aioseo siteseo surerank seopress seo-framework slim-seo)

for s in $SUITES; do
  wpc plugin deactivate --all --quiet
  if [[ $s == none ]]; then wpc plugin activate woocommerce --quiet; else wpc plugin activate woocommerce ${PLUGIN[$s]} --quiet; fi
  echo "== $s"
  wpc eval-file $SCRIPT indexation | res | python3 -c '
import json,sys
d=json.load(sys.stdin)
print("  sitemap:", d.get("sitemap"), "coming_soon:", d["coming_soon"])
for k,v in d["pages"].items():
    if v: print("  %-15s noindex=%-5s in_sitemap=%s" % (k, v["rendered"].get("noindex"), v["in_sitemap"]))
for v in d["special"]:
    if v.get("url"): print("  %-15s noindex=%-5s in_sitemap=%-5s canonical=%s" % (v["kind"], v["rendered"].get("noindex"), v["in_sitemap"], v["rendered"].get("canonical")))
'
done

echo "== reads"
wpc eval-file $SCRIPT products | res | python3 -c '
import json,sys
for p in json.load(sys.stdin)["products"]:
    print("  %(id)s %(type)s %(status)s vis=%(visibility)s stock=%(stock_status)s short=%(short_words)s long=%(long_words)s owner=%(description_owner)s noalt=%(images_missing_alt)s var=%(variations)s" % p)'
wpc eval-file $SCRIPT product 13 | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  product 13:", d["short_description"], d["images_detail"], sorted(d["context"]))'
wpc eval-file $SCRIPT product 17 | res | python3 -c 'import json,sys; print("  variation 17:", json.load(sys.stdin).get("error"))'
wpc eval-file $SCRIPT categories | res | python3 -c '
import json,sys
for c in json.load(sys.stdin)["categories"]: print("  cat %(id)s %(name)s products=%(products)s desc_words=%(desc_words)s thin=%(thin)s" % c)'

echo "== writes"
NEW=$(print -rn -- "WSG short description for the probe." | base64)
wpc eval-file $SCRIPT set short 13 b64:$NEW | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  short dry-run:", d["mode"], d["rows"][0]["before"], "->", d["rows"][0]["after"])'
out=$(wpc eval-file $SCRIPT set short 13 b64:$NEW apply | res)
print -r -- "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  short apply:", d["mode"], d["readback"])'
echo "  rendered:" $(curl -sL $BASE/product/probe-simple/ | grep -c "WSG short description")
rb=$(print -r -- "$out" | python3 -c 'import json,sys; print(json.load(sys.stdin)["rollback"].split()[-2])')
wpc eval-file $SCRIPT set short 13 $rb apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  short rollback:", d["readback"], d["rows"][0]["after"])'

CAT=$(print -rn -- "<p>WSG category description with <strong>markup</strong>.</p>" | base64)
out=$(wpc eval-file $SCRIPT set catdesc 17 b64:$CAT apply | res)
print -r -- "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  catdesc apply:", d["mode"], d["readback"])'
echo "  rendered:" $(curl -sL $BASE/product-category/probe-widgets/ | grep -c "WSG category description")
rb=$(print -r -- "$out" | python3 -c 'import json,sys; print(json.load(sys.stdin)["rollback"].split()[-2])')
wpc eval-file $SCRIPT set catdesc 17 $rb apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  catdesc rollback:", d["readback"], d["rows"][0]["after"])'

echo "== refusals"
for args in "set price 13 b64:MTA= apply" "set sku 13 b64:eA== apply" "set short 17 b64:eA== apply" "set long 13 b64:eA== apply" "set catdesc 999 b64:eA=="; do
  print -n "  $args: "; wpc eval-file $SCRIPT ${=args} | res | python3 -c 'import json,sys; print(json.load(sys.stdin).get("error","NOT REFUSED")[:70])'
done
