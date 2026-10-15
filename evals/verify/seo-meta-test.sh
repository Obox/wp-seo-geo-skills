#!/usr/bin/env zsh
# Round-trip scripts/seo_meta.php against every first-class suite on the probe site.
# For each suite: dry run, apply, check rendered <title>/robots, then reset to defaults.
# Usage: evals/verify/seo-meta-test.sh [suite-slug ...]
set -u
ROOT=${0:A:h:h:h}
SITE=$ROOT/evals/sites/probe
SCRIPT=$ROOT/scripts/seo_meta.php
BASE=http://127.0.0.1:8881
export WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
wpc() { wp --path=$SITE --user=admin "$@" 2>/dev/null; }
res() { sed -n '/BEGIN WP-SEO-GEO RESULT/,/END WP-SEO-GEO RESULT/p' | sed '1d;$d'; }

typeset -A PLUGIN=(
  yoast wordpress-seo rankmath seo-by-rank-math aioseo all-in-one-seo-pack siteseo siteseo
  surerank surerank seopress wp-seopress seo-framework autodescription slim-seo slim-seo
)
SUITES=("$@")
(( $#SUITES )) || SUITES=(yoast rankmath aioseo siteseo surerank seopress seo-framework slim-seo)

for s in $SUITES; do
  wpc plugin deactivate --all --quiet
  wpc plugin activate woocommerce ${PLUGIN[$s]} --quiet
  echo "== $s"
  dry=$(wpc eval-file $SCRIPT set post 5 title="WSG $s title" noindex=true | res)
  echo "$dry" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  dry-run:", d.get("mode"), len(d.get("rows",[])), "rows", d.get("error",""))'
  out=$(wpc eval-file $SCRIPT set post 5 title="WSG $s title" description="WSG $s desc" noindex=true apply | res)
  echo "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  apply:", d.get("mode"), [r["stored"] for r in d.get("readback",[])], d.get("error",""), d.get("stopped",""))'
  html=$(curl -s $BASE/probe-post/)
  echo "  rendered post:" $(echo $html | grep -oE '<title>[^<]*' | head -1) "|" $(echo $html | grep -oE "<meta name=.robots. content=.[^'\"]*" | head -1)
  wpc eval-file $SCRIPT set post 5 title= description= noindex=default apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  reset post:", [r["stored"] for r in d.get("readback",[])], d.get("error",""))'

  case $s in
    yoast|aioseo|seopress)
      wpc eval-file $SCRIPT set post 5 focus_keyword="wsg kw" og_title="WSG OG $s" apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  social apply:", [r["stored"] for r in d.get("readback",[])], d.get("error",""))'
      echo "  rendered og:" $(curl -s $BASE/probe-post/ | grep -oE "<meta property=.og:title. content=.[^'\"]*" | head -1)
      wpc eval-file $SCRIPT set post 5 focus_keyword= og_title= apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  social reset:", [r["stored"] for r in d.get("readback",[])], d.get("error",""))' ;;
    rankmath)
      wpc eval-file $SCRIPT set post 5 focus_keyword="wsg kw" nofollow=true apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  kw+nofollow apply:", [r["stored"] for r in d.get("readback",[])], d.get("error",""))'
      echo "  rendered robots:" $(curl -s $BASE/probe-post/ | grep -oE "<meta name=.robots. content=.[^'\"]*" | head -1)
      wpc eval-file $SCRIPT set post 5 focus_keyword= nofollow=default apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  kw+nofollow reset:", [r["stored"] for r in d.get("readback",[])], d.get("error",""))' ;;
  esac

  tout=$(wpc eval-file $SCRIPT set term 17 title="WSG $s cat" description="WSG $s cat desc" apply | res)
  echo "$tout" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  term apply:", d.get("mode"), [r["stored"] for r in d.get("readback",[])], d.get("error",""))'
  echo "  rendered term:" $(curl -s $BASE/product-category/probe-widgets/ | grep -oE '<title>[^<]*' | head -1)
  wpc eval-file $SCRIPT set term 17 title= description= apply | res | python3 -c 'import json,sys; d=json.load(sys.stdin); print("  reset term:", [r["stored"] for r in d.get("readback",[])], d.get("error",""))'
  echo "  after reset post:" $(curl -s $BASE/probe-post/ | grep -oE '<title>[^<]*' | head -1)
done
