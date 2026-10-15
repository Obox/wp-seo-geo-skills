#!/usr/bin/env zsh
# wp-schema snippet patterns: Organization sameAs and a FAQPage node through rank_math/json_ld and wpseo_schema_graph.
# Installs evals/verify/schema-snippets.php as a must-use plugin on the probe, checks rendered JSON-LD, removes it.
set -u
ROOT=${0:A:h:h:h}
SITE=$ROOT/evals/sites/probe
MU=$SITE/wp-content/mu-plugins/wsg-schema-snippets.php
BASE=http://127.0.0.1:8881
export WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE"
wpc() { wp --path=$SITE --user=admin "$@" 2>/dev/null; }
only() { wpc plugin deactivate --all --quiet; wpc plugin activate woocommerce "$@" --quiet; }
show() {
  for u in "$BASE/" "$BASE/cf-widget-cleaning-guide/"; do
    python3 $ROOT/scripts/schema_check.py "$u" --json | python3 -c '
import json,sys; d=json.load(sys.stdin)
org=[e for e in d["entities"] if set(e["types"]) & {"Organization","LocalBusiness"} and not e["nested_in"]]
same=[]
for b in d.get("data", []):
    nodes=b.get("@graph", [b]) if isinstance(b, dict) else b
    for n in nodes if isinstance(nodes, list) else [nodes]:
        if isinstance(n, dict) and set(n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")]) & {"Organization","LocalBusiness"}:
            same += n.get("sameAs") or []
print("  %-48s blocks=%s org=%d sameAs=%s FAQPage=%s errors=%s" % (d["url"], [b[0] for b in d["blocks"]], len(org), same,
      any("FAQPage" in e["types"] for e in d["entities"]), [f["code"] for f in d["findings"] if f["severity"] in ("critical","high","medium")]))'
  done
}
for suite in seo-by-rank-math wordpress-seo; do
  only $suite
  # Yoast prints Organization only when a company name and a logo are set; set both for the test and clear them after.
  if [[ $suite == wordpress-seo ]]; then
    LOGO=$(wpc post list --post_type=attachment --posts_per_page=1 --field=ID | grep -E "^[0-9]+$" | head -1)
    wpc option patch update wpseo_titles company_name "Probe Co" --quiet
    wpc option patch update wpseo_titles company_logo_id $LOGO --quiet
  fi
  echo "== $suite, before"
  show
  cp $ROOT/evals/verify/schema-snippets.php $MU
  echo "== $suite, with snippet"
  show
  rm -f $MU
  if [[ $suite == wordpress-seo ]]; then
    wpc option patch update wpseo_titles company_name "" --quiet
    wpc option patch update wpseo_titles company_logo_id 0 --quiet
    wpc option patch update wpseo_titles company_logo "" --quiet
  fi
done
only seo-by-rank-math elementor
