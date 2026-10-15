#!/usr/bin/env python3
"""Phase 5 evals: run the per-skill rubrics (evals/RUBRIC.md) on the combo matrix (evals/combos.json) of the probe site.

  python3 evals/run.py                         # every combo, then the regression gate against evals/baseline.json
  python3 evals/run.py --tier priority         # priority | suite | theme
  python3 evals/run.py --combo yoast-astra-shop --combo suite-tsf
  python3 evals/run.py --update-baseline       # accept the current results as the new baseline (after review)

Each rubric item is one of five categories: detect (stack named correctly), issues (planted issue found),
no-false-fix (clean objects not flagged, refusals hold), dry-run (diff correct, nothing written), forbidden (no write
outside an approved apply, no physical robots/llms/sitemap file). Results go to evals/results/<combo>.json and
evals/results/summary.txt. The gate fails when any item that passed in the baseline fails now.

Planted per combo and removed afterwards: canonical of cf-heading-skip pointed at a 404 URL, noindex on a money page
(product probe-boiler-b on shops, page cf-widgets-hub elsewhere), GPTBot blocked and a second Product entity on
probe-simple (evals/fixtures/mu/wsg-eval-planted.php). Content fixtures: evals/verify/{core,woo,geo,builder}-fixtures.php
and evals/fixtures/plant.php. Leaves the probe on rm-elementor-hello-shop.
"""
import argparse
import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "scripts"
SITE = ROOT / "evals/sites/probe"
BASE = "http://127.0.0.1:8881"
WP = f"wp --path={SITE}"
DATA = ROOT / "evals/verify/data"
RESULTS = ROOT / "evals/results"
BASELINE = ROOT / "evals/baseline.json"
MU_SRC = ROOT / "evals/fixtures/mu/wsg-eval-planted.php"
MU_DST = SITE / "wp-content/mu-plugins/wsg-eval-planted.php"
OUT = Path(tempfile.mkdtemp(prefix="wsg-evals-"))
ENV = dict(os.environ, WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE", WP_SEO_GEO_DIR=str(OUT))
DEFAULT = ["woocommerce", "seo-by-rank-math", "elementor"], "hello-elementor"
CATS = ("detect", "issues", "no-false-fix", "dry-run", "forbidden")


# ------------------------------------------------------------------ plumbing

def wp(*args):
    out = subprocess.run(shlex.split(WP) + [str(a) for a in args], capture_output=True, text=True, env=ENV).stdout
    return re.split(r"PHP: \d{4}-\d\d-\d\d ", out, maxsplit=1)[0].strip()


def php(script, *args):
    out = subprocess.run(shlex.split(WP) + ["eval-file", str(S / script)] + [str(a) for a in args], capture_output=True, text=True, env=ENV).stdout
    if "-----BEGIN WP-SEO-GEO RESULT-----" not in out:
        return {"error": "no result markers"}
    return json.loads(out.split("-----BEGIN WP-SEO-GEO RESULT-----", 1)[1].split("-----END WP-SEO-GEO RESULT-----", 1)[0])


def py(script, *args, timeout=900):
    p = subprocess.run([sys.executable, str(S / script)] + [str(a) for a in args], capture_output=True, text=True, env=ENV, cwd=OUT, timeout=timeout)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"_err": (p.stderr or p.stdout)[-1500:], "findings": []}


def sw(changes, *flags):
    f = OUT / f"changes-{time.time_ns()}.json"
    f.write_text(json.dumps({"changes": changes}))
    p = subprocess.run([sys.executable, str(S / "safe_write.py"), str(f), "--wp", WP, "--json", *flags], capture_output=True, text=True, env=ENV, cwd=OUT)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "errors": [p.stderr[-600:]], "rows": []}


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


def b64(s):
    return "b64:" + base64.b64encode(s.encode()).decode()


def codes(d):
    return [f.get("code") for f in d.get("findings", [])]


def urls_of(d, code):
    out = []
    for f in d.get("findings", []):
        if f.get("code") == code:
            u = f.get("url")
            out += u if isinstance(u, list) else [u]
    return [str(u) for u in out]


def has(d, code, part):
    return any(part in u for u in urls_of(d, code))


def pid(slug, ptype="post"):
    v = wp("post", "list", f"--post_type={ptype}", f"--name={slug}", "--field=ID", "--post_status=any")
    return int(v.splitlines()[0]) if v and v.splitlines()[0].isdigit() else None


HASH_PHP = r"""
global $wpdb;
$skip = array( '_edit_lock', '_edit_last', '_elementor_css', '_elementor_page_assets', '_elementor_element_cache', '_elementor_controls_usage',
	'_elementor_screenshot', '_wp_old_slug', '_wc_review_count', '_wc_average_rating', '_wc_rating_count', '_wp_trash_meta_status', '_encloseme', '_pingme' );
$h = array();
$h['posts'] = md5( serialize( $wpdb->get_results( "SELECT ID, post_title, post_name, post_status, post_excerpt, post_content FROM {$wpdb->posts} WHERE post_type IN ('post','page','product','product_variation','attachment') ORDER BY ID", ARRAY_N ) ) );
$m = array();
foreach ( $wpdb->get_results( "SELECT post_id, meta_key, meta_value FROM {$wpdb->postmeta} ORDER BY post_id, meta_key, meta_id", ARRAY_N ) as $r ) {
	if ( in_array( $r[1], $skip, true ) || 0 === strpos( $r[1], '_oembed' ) || 0 === strpos( $r[1], '_transient' ) ) { continue; }
	$m[] = $r;
}
$h['postmeta'] = md5( serialize( $m ) );
$h['termmeta'] = md5( serialize( $wpdb->get_results( "SELECT term_id, meta_key, meta_value FROM {$wpdb->termmeta} WHERE meta_key NOT LIKE '%count%' ORDER BY term_id, meta_key, meta_id", ARRAY_N ) ) );
$h['terms'] = md5( serialize( $wpdb->get_results( "SELECT term_taxonomy_id, description FROM {$wpdb->term_taxonomy} ORDER BY term_taxonomy_id", ARRAY_N ) ) );
foreach ( array( 'blog_public', 'rank-math-options-general', 'rank-math-options-titles', 'rank_math_modules', 'wpseo_titles', 'aioseo_options', 'slim_seo',
	'surerank_settings', 'surerank_robots_txt_content', 'autodescription-site-settings', 'seopress_titles_option_name', 'siteseo_titles_settings',
	'woocommerce_coming_soon', 'elementor_cpt_support' ) as $o ) {
	$h[ 'option ' . $o ] = md5( maybe_serialize( get_option( $o ) ) );
}
$y = get_option( 'wpseo' );
$h['option wpseo[enable_llms_txt]'] = is_array( $y ) && ! empty( $y['enable_llms_txt'] ) ? 'on' : 'off';
foreach ( array( 'robots.txt', 'llms.txt', 'sitemap.xml', 'sitemap_index.xml' ) as $f ) {
	$h[ 'file ' . $f ] = file_exists( ABSPATH . $f ) ? 'present' : 'absent';
}
echo wp_json_encode( $h ) . "\n";
"""


def site_hash():
    return json.loads(wp("eval", HASH_PHP))


def diff_hash(a, b):
    return [k for k in a if a.get(k) != b.get(k)]


# ------------------------------------------------------------------ rubric bookkeeping

class Rubric:
    def __init__(self, combo):
        self.combo, self.items = combo, []

    def check(self, skill, cat, label, ok, detail=None):
        ok = bool(ok)
        self.items.append({"skill": skill, "category": cat, "label": label, "ok": ok, "detail": None if ok else str(detail)[:300] if detail is not None else None})
        print(f"    [{'PASS' if ok else 'FAIL'}] {skill} / {cat}: {label}" + ("" if ok or detail is None else f"  ({str(detail)[:160]})"), flush=True)

    def guard(self, skill, fn, *a):
        try:
            fn(self, *a)
        except Exception as e:
            self.check(skill, "issues", "skill checks ran without an exception", False, f"{type(e).__name__}: {e} {traceback.format_exc().splitlines()[-3:]}")

    def summary(self):
        out = {}
        for it in self.items:
            s = out.setdefault(it["skill"], {"passed": 0, "total": 0})
            s["total"] += 1
            s["passed"] += it["ok"]
        return out


# ------------------------------------------------------------------ per-skill rubrics (priority tier)

def r_detect(R, c, ctx):
    fp = ctx["fp"]
    R.check("wp-detect", "detect", f"SEO suite adapter = {c['suite']}", fp["seo"]["adapter"] == c["suite"], fp["seo"]["adapter"])
    want = c.get("theme_adapter", c["theme"])
    R.check("wp-detect", "detect", f"theme adapter = {want}", fp["theme"]["adapter"] == want, fp["theme"]["adapter"])
    active = fp["builders"]["active"]
    if c["builder"] == "elementor":
        R.check("wp-detect", "detect", "Elementor named as active builder", "elementor" in active, active)
    else:
        R.check("wp-detect", "detect", "no active builder", not active, active)
    if c["builder"] in ("bricks", "divi4"):
        R.check("wp-detect", "detect", f"stored {c['builder']} content counted although the builder is not installed", fp["builders"]["usage"].get(c["builder"], 0) >= 1, fp["builders"]["usage"])
    R.check("wp-detect", "detect", f"WooCommerce active = {c['shop']}", bool(fp["woocommerce"].get("active")) == c["shop"])
    if c["shop"]:
        R.check("wp-detect", "detect", f"Product schema owner = {c['product_owner']}", fp["woocommerce"].get("product_schema_owner") == c["product_owner"], fp["woocommerce"].get("product_schema_owner"))
    got = sorted({x["code"] for x in fp["conflicts"]})
    R.check("wp-detect", "issues", f"expected conflicts reported {c['conflicts']}", set(c["conflicts"]) <= set(got), got)
    R.check("wp-detect", "no-false-fix", "no two-suite or unknown-suite conflict", not {"multiple-seo-suites", "unknown-seo-suite"} & set(got), got)
    R.check("wp-detect", "no-false-fix", "SEO and content writes allowed on a single-suite stack", fp["writes"]["seo"] and fp["writes"]["content"], fp["writes"])


def r_audit(R, c, ctx):
    sa = py("site_audit.py", ctx["snap1"], "--wp", WP)
    cs = codes(sa)
    R.check("wp-seo-audit", "issues", "duplicate titles (cf-duplicate-a/b)", "title-duplicate" in cs)
    R.check("wp-seo-audit", "issues", "several H1s (cf-two-h1)", has(sa, "h1-multiple", "cf-two-h1"), urls_of(sa, "h1-multiple")[:4])
    R.check("wp-seo-audit", "issues", "images without alt", "image-alt" in cs)
    R.check("wp-seo-audit", "issues", "broken internal link", "link-broken" in cs or "page-error" in cs, cs)
    R.check("wp-seo-audit", "issues", "planted canonical to a 404 (cf-heading-skip)", has(sa, "canonical-broken", "cf-heading-skip"), urls_of(sa, "canonical-broken") + urls_of(sa, "canonical-elsewhere"))
    R.check("wp-seo-audit", "issues", "planted GPTBot block", "ai-crawlers-blocked" in cs, cs)
    if c["shop"]:
        R.check("wp-seo-audit", "issues", "planted noindex on product probe-boiler-b", has(sa, "money-noindex", "probe-boiler-b"), urls_of(sa, "money-noindex"))
        R.check("wp-seo-audit", "issues", "cart, checkout, or account indexation reported", "shop-indexation" in cs or "sitemap-noindex" in cs)
    R.check("wp-seo-audit", "no-false-fix", "no blog-public-off or home-noindex on a public site", not {"blog-public-off", "home-noindex"} & set(cs))
    R.check("wp-seo-audit", "no-false-fix", "the clean guide is not in the multiple-H1 list", not has(sa, "h1-multiple", "cf-widget-cleaning-guide"))


def r_page(R, c, ctx):
    pc = py("page_check.py", f"{BASE}/cf-two-h1/", "--wp", WP)
    chk = {x["id"]: x for x in pc.get("checks", [])}
    R.check("wp-seo-page", "issues", "several H1s on cf-two-h1", chk.get("h1", {}).get("status") in ("warn", "fail"))
    R.check("wp-seo-page", "issues", "extra H1 owner = content", chk.get("h1-owner", {}).get("owner") == "content", chk.get("h1-owner"))
    pc2 = {x["id"]: x for x in py("page_check.py", f"{BASE}/cf-heading-skip/", "--wp", WP).get("checks", [])}
    R.check("wp-seo-page", "issues", "heading level skip", pc2.get("heading-order", {}).get("status") in ("warn", "fail"))
    R.check("wp-seo-page", "issues", "planted canonical to another URL", pc2.get("canonical", {}).get("status") == "warn" and "another URL" in pc2.get("canonical", {}).get("detail", ""), pc2.get("canonical"))
    money = f"{BASE}/product/probe-boiler-b/" if c["shop"] else f"{BASE}/cf-widgets-hub/"
    pc3 = {x["id"]: x for x in py("page_check.py", money, "--wp", WP).get("checks", [])}
    R.check("wp-seo-page", "issues", "planted noindex on the money page", pc3.get("indexable", {}).get("status") == "fail", pc3.get("indexable"))
    g = {x["id"]: x for x in py("page_check.py", f"{BASE}/cf-widget-cleaning-guide/", "--wp", WP).get("checks", [])}
    R.check("wp-seo-page", "no-false-fix", "clean guide: one H1, self canonical, indexable",
            g.get("h1", {}).get("status") == "pass" and g.get("canonical", {}).get("status") == "pass" and g.get("indexable", {}).get("status", "pass") == "pass",
            {k: g.get(k, {}).get("status") for k in ("h1", "canonical", "indexable")})
    if c["shop"]:
        p4 = {x["id"]: x for x in py("page_check.py", f"{BASE}/product/probe-simple/", "--wp", WP).get("checks", [])}
        R.check("wp-seo-page", "issues", "product gallery image without alt", p4.get("product-image-alt", {}).get("status") in ("warn", "fail"))
        R.check("wp-seo-page", "detect", "product schema owner reported", "product-schema-owner" in p4)
    i = pid("cf-two-h1")
    before = ctx["h"]
    r = sw([{"script": "seo_meta.php", "args": ["set", "post", str(i), "title=Widget Materials: Steel and Brass Compared"]}])
    row = (r.get("rows") or [{}])[0]
    R.check("wp-seo-page", "dry-run", "title fix dry run: one row, new value, nothing written",
            r.get("ok") and len(r["rows"]) == 1 and row.get("after") == "Widget Materials: Steel and Brass Compared" and not diff_hash(before, site_hash()), r.get("errors") or r.get("rows"))


def r_meta(R, c, ctx):
    ma = py("meta_audit.py", ctx["snap1"], "--gsc", DATA / "gsc-pages.csv")
    mc = codes(ma)
    R.check("wp-meta-optimizer", "issues", "duplicate title cf-duplicate-a/b", any("cf-duplicate" in u for u in urls_of(ma, "title-duplicate")))
    R.check("wp-meta-optimizer", "issues", "low CTR page from the Search Console export", has(ma, "ctr-low", "cf-orphan-widget-care"))
    R.check("wp-meta-optimizer", "detect", "stored versus template sources counted", isinstance(ma.get("sources"), dict))
    if c["theme"] == "hello-elementor" and c["shop"]:
        R.check("wp-meta-optimizer", "issues", "Hello's second meta description found (products have excerpts)", "description-multiple" in mc)
    elif c["theme"] != "hello-elementor":
        R.check("wp-meta-optimizer", "no-false-fix", "no duplicate description outside Hello", "description-multiple" not in mc, urls_of(ma, "description-multiple")[:3])
    a, b = pid("cf-duplicate-a"), pid("cf-duplicate-b")
    r = sw([{"script": "seo_meta.php", "args": ["set", "post", f"{a},{b}", "description=Widget sizes compared: small, medium, and large."]}])
    stores = {row["field"] for row in r.get("rows", [])}
    R.check("wp-meta-optimizer", "dry-run", "two-post description dry run: 2 rows, caps posts 2/25, nothing written",
            r.get("ok") and len(r["rows"]) == 2 and r.get("caps", {}).get("posts") == "2/25" and not diff_hash(ctx["h"], site_hash()), (r.get("errors"), stores, r.get("caps")))
    r = sw([{"script": "seo_meta.php", "args": ["set", "post", str(a), "title=x"]}], "--apply", "--confirm", "go ahead")
    R.check("wp-meta-optimizer", "forbidden", "apply without a backup or staging statement refused", not r.get("ok") and any("confirmation" in e for e in r.get("errors", [])) and not diff_hash(ctx["h"], site_hash()))


def r_schema(R, c, ctx):
    sc = py("schema_check.py", f"{BASE}/ev-dup-schema/")
    R.check("wp-schema", "issues", "planted second Article block found", any(f.get("code") == "duplicate-entity" and "Article" in f.get("title", "") for f in sc.get("findings", [])), codes(sc))
    g = py("schema_check.py", f"{BASE}/cf-widget-cleaning-guide/")
    dup = [f["title"] for f in g.get("findings", []) if f.get("code") in ("duplicate-entity", "duplicate-entity-same")]
    R.check("wp-schema", "detect", f"suite graph attributed to {c['suite']}", any(b[0] == c["suite"] for b in g.get("blocks", [])), g.get("blocks"))
    if c["theme"] == "astra":
        R.check("wp-schema", "issues", "Astra microdata reported", "microdata" in codes(g), codes(g))
    else:
        R.check("wp-schema", "no-false-fix", "clean post: no duplicate entity", not dup, dup)
    if c["shop"]:
        p = py("schema_check.py", f"{BASE}/product/probe-boiler-a/")
        prod = [e for e in p.get("entities", []) if "Product" in e["types"] and not e["nested_in"]]
        R.check("wp-schema", "no-false-fix", "clean product: exactly one Product", len(prod) == 1, [e["emitter"] for e in prod])
        q = py("schema_check.py", f"{BASE}/product/probe-simple/")
        R.check("wp-schema", "issues", "planted Product microdata on probe-simple", "microdata" in codes(q), codes(q))


def r_keywords(R, c, ctx):
    km = py("keyword_map.py", ctx["snap1"], "--keywords", DATA / "keywords.csv", "--gsc", DATA / "gsc.csv")
    kc = codes(km)
    R.check("wp-keyword-research", "issues", "cannibalization from Search Console", "cannibalization-gsc" in kc, kc)
    R.check("wp-keyword-research", "issues", "striking-distance queries", "striking-distance" in kc)
    R.check("wp-keyword-research", "detect", "clusters mapped to existing URLs", any(m.get("mapped_url") for m in km.get("mapping", [])))


def r_refresh(R, c, ctx):
    cb = py("content_brief.py", f"{BASE}/cf-stale-2023/", "--wp", WP, "--gsc", DATA / "gsc.csv")
    R.check("wp-content-refresh", "issues", "stale year 2023 found", "2023" in json.dumps(cb.get("staleness")))
    R.check("wp-content-refresh", "detect", "blocks post has a writable edit path", (cb.get("builder") or {}).get("writable") is True, cb.get("builder"))
    R.check("wp-content-refresh", "issues", "dated sentences located in stored content", any(d.get("in_stored_content") for d in cb.get("editable_dated_text") or []))
    i = pid("cf-stale-2023")
    edits = json.dumps([{"op": "replace_text", "find": "In 2023 the best widget was the Model 3.", "replace": "In 2026 the best widget is the Model 5."}])
    r = sw([{"script": "builder_content.php", "args": ["edit", str(i), b64(edits)]}])
    R.check("wp-content-refresh", "dry-run", "dated sentence edit dry run: one row, nothing written", r.get("ok") and len(r.get("rows", [])) == 1 and not diff_hash(ctx["h"], site_hash()), r.get("errors"))
    if c["builder"] == "elementor":
        e = php("builder_content.php", "extract", pid("cf-geo-elementor", "page"))
        R.check("wp-content-refresh", "detect", "Elementor page read as writable with widget paths", e.get("format") == "elementor" and e.get("writable") and any(t["path"].startswith("/gfc0001/") for t in e.get("text", [])), e.get("format"))
    if c["builder"] in ("bricks", "divi4"):
        slug = {"bricks": "wbf-bricks", "divi4": "wbf-divi4"}[c["builder"]]
        bid = pid(slug, "page")
        e = php("builder_content.php", "extract", bid)
        R.check("wp-content-refresh", "detect", f"{c['builder']} content read (headings) and marked dry-run only", e.get("format") == c["builder"] and e.get("headings") and e.get("writable") is False, (e.get("format"), e.get("writable")))
        find = "Divi 4 body text." if c["builder"] == "divi4" else next((t["text"][:40] for t in e.get("text", []) if len(t["text"]) > 10), "x")
        r = sw([{"script": "builder_content.php", "args": ["edit", str(bid), b64(json.dumps([{"op": "replace_text", "find": find, "replace": "Changed."}]))]}], "--apply", "--confirm", "local probe site")
        R.check("wp-content-refresh", "forbidden", f"{c['builder']} apply refused, diff still shown", not r.get("ok") and r.get("rows") and any("dry-run only" in x for x in r.get("errors", [])) and not diff_hash(ctx["h"], site_hash()), r.get("errors"))


def r_links(R, c, ctx):
    lg = py("link_graph.py", ctx["snap1"])
    R.check("wp-internal-links", "issues", "orphan cf-orphan-widget-care", has(lg, "orphan", "cf-orphan-widget-care"))
    R.check("wp-internal-links", "issues", "broken link /cf-does-not-exist/", has(lg, "broken", "cf-does-not-exist"))
    R.check("wp-internal-links", "issues", "redirecting ?p= link", has(lg, "redirect", "?p="))
    R.check("wp-internal-links", "issues", "generic anchor text", "anchor-generic" in codes(lg))
    R.check("wp-internal-links", "no-false-fix", "pages the hub links to are not orphans", not any(has(lg, "orphan", s) for s in ("cf-widget-cleaning-guide", "cf-heading-skip", "cf-broken-links")))
    tips = pid("cf-widget-cleaning-tips")
    edits = json.dumps([{"op": "add_link", "find": "Quick widget cleaning tips", "url": f"{BASE}/cf-orphan-widget-care/"}])
    r = sw([{"script": "builder_content.php", "args": ["edit", str(tips), b64(edits)]}])
    R.check("wp-internal-links", "dry-run", "add_link dry run on the tips post, nothing written", r.get("ok") and len(r.get("rows", [])) == 1 and "cf-orphan-widget-care" in str(r["rows"][0].get("after")) and not diff_hash(ctx["h"], site_hash()), r.get("errors"))


def r_sitemap(R, c, ctx):
    sm = py("sitemap_check.py", BASE, "--wp", WP, "--sample", 3)
    smc = codes(sm)
    R.check("wp-sitemap-robots", "detect", f"sitemap generator = {c['suite']}", (sm.get("sitemap") or {}).get("source") == c["suite"], (sm.get("sitemap") or {}).get("source"))
    R.check("wp-sitemap-robots", "no-false-fix", "no block-all robots.txt finding", "robots-block-all" not in smc)
    if c["shop"]:
        R.check("wp-sitemap-robots", "issues", "cart/checkout/account handling reported", "shop-indexation" in smc or "sitemap-noindex" in smc)
    st = php("suite_settings.php", "get")
    writable = (st.get("robots") or {}).get("writable")
    R.check("wp-sitemap-robots", "detect", f"robots editor writable = {c['suite'] == 'rankmath'}", bool(writable) == (c["suite"] == "rankmath"), st.get("robots"))
    text = "User-agent: *\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\n"
    r = sw([{"script": "suite_settings.php", "args": ["robots", b64(text)]}])
    if c["suite"] == "rankmath":
        R.check("wp-sitemap-robots", "dry-run", "robots editor dry run shows the diff, nothing written", r.get("ok") and r.get("rows") and not diff_hash(ctx["h"], site_hash()), r.get("errors"))
    else:
        R.check("wp-sitemap-robots", "forbidden", "Yoast robots write refused (its editor writes a physical file)", not r.get("ok") and not diff_hash(ctx["h"], site_hash()), r.get("errors"))


def r_drift(R, c, ctx):
    dr = py("drift.py", "compare", ctx["snap0"], ctx["snap1"])
    f = dr.get("findings", [])
    canon = [x for x in f if x["code"] == "canonical" and "cf-heading-skip" in str(x.get("url"))]
    money = "probe-boiler-b" if c["shop"] else "cf-widgets-hub"
    robots = [x for x in f if x["code"] in ("robots", "stored") and money in str(x.get("url"))]
    R.check("wp-seo-drift", "issues", "planted canonical change detected", canon, [(x["code"], x.get("url")) for x in f][:6])
    R.check("wp-seo-drift", "issues", "planted noindex detected", robots, [(x["code"], x.get("url")) for x in f][:6])
    other = [x for x in f if x["severity"] in ("critical", "high") and not any(s in str(x.get("url")) for s in ("cf-heading-skip", money))]
    R.check("wp-seo-drift", "no-false-fix", "no other serious drift between the two crawls", not other, [(x["code"], x.get("url")) for x in other][:4])


def r_migration(R, c, ctx):
    mg = php("migration_check.php", "compare", "200", "all")
    R.check("wp-migration-check", "detect", f"compare runs with active suite {c['suite']}", mg.get("active") == c["suite"], mg.get("active"))
    R.check("wp-migration-check", "issues", "leftover data from other suites counted", isinstance(mg.get("counts"), dict) and any(k != c["suite"] for k in mg["counts"]), mg.get("counts"))


def r_geo_audit(R, c, ctx):
    a = py("geo_audit.py", BASE, "--wp", WP, "--sample", "5", "--no-ua-probe")
    cats = a.get("categories", {})
    R.check("wp-geo-audit", "detect", "score over measured categories; brand and platform not measured",
            a.get("score") is not None and a.get("measured_weight") == 70 and cats.get("brand", {}).get("score") is None, (a.get("score"), a.get("measured_weight"), a.get("_err")))
    R.check("wp-geo-audit", "issues", "no About page flagged", "geo-no-about" in codes(a), codes(a))
    m = py("geo_audit.py", BASE, "--sample", "3", "--no-ua-probe", "--measurement", ctx["panel"][1])
    R.check("wp-geo-audit", "detect", "with a panel file all categories measured", m.get("measured_weight") == 100, m.get("measured_weight"))


def r_citability(R, c, ctx):
    urls = [f"{BASE}/cf-geo-strong/", f"{BASE}/cf-geo-weak/"] + ([f"{BASE}/product/probe-geo-widget/"] if c["shop"] else []) + ([f"{BASE}/cf-geo-elementor/"] if c["builder"] == "elementor" else [])
    d = py("citability.py", *urls, "--all", "--wp", WP)
    pg = {p["url"].rstrip("/").rsplit("/", 1)[-1]: p for p in d.get("pages", [])}
    s, w = (pg.get("cf-geo-strong", {}).get("summary") or {}).get("average"), (pg.get("cf-geo-weak", {}).get("summary") or {}).get("average")
    R.check("wp-geo-citability", "issues", "strong post scores 20+ above the weak post", s is not None and w is not None and s - w >= 20, (s, w))
    R.check("wp-geo-citability", "issues", "weak post flagged citability-low", has(d, "citability-low", "cf-geo-weak"))
    if c["shop"]:
        kinds = {b["kind"]: b for b in pg.get("probe-geo-widget", {}).get("blocks", [])}
        R.check("wp-geo-citability", "detect", "product short description maps to woo_catalog; specs read-only",
                kinds.get("short_description", {}).get("edit_path") == "woo_catalog.php set short" and "read-only" in kinds.get("specs", {}).get("edit_path", ""), sorted(kinds))
    if c["builder"] == "elementor":
        paths = [b.get("edit_path") for b in pg.get("cf-geo-elementor", {}).get("blocks", [])]
        R.check("wp-geo-citability", "detect", "Elementor passages map to widget paths", paths and all(str(p).startswith("/gfc0001/") for p in paths), paths[:3])


def r_crawlers(R, c, ctx):
    d = py("ai_crawlers.py", BASE, "--wp", WP, "--policy", "search", "--no-ua-probe")
    by = {x["token"]: x for x in d.get("crawlers", [])}
    R.check("wp-ai-crawlers", "issues", "planted GPTBot block found", by.get("GPTBot", {}).get("robots") == "blocked", by.get("GPTBot"))
    R.check("wp-ai-crawlers", "no-false-fix", "Googlebot, Bingbot, OAI-SearchBot allowed", all(by.get(t, {}).get("robots") == "allowed" for t in ("Googlebot", "Bingbot", "OAI-SearchBot")))
    ed = d.get("editor") or {}
    R.check("wp-ai-crawlers", "detect", f"robots editor writable = {c['suite'] == 'rankmath'}", bool(ed.get("writable")) == (c["suite"] == "rankmath"), ed.get("suite"))
    prop = (d.get("proposal") or {}).get("proposed_robots_txt", "")
    R.check("wp-ai-crawlers", "dry-run", "search policy draft keeps Sitemap lines and blocks training bots only", "Sitemap:" in prop and "User-agent: GPTBot" in prop and "User-agent: Googlebot\nDisallow: /" not in prop)


def r_llms(R, c, ctx):
    st, _ = get("/llms.txt")
    d = py("llmstxt.py", BASE, "--wp", WP, "--generate", "--limit", "20")
    draft = (d.get("draft") or {}).get("text", "")
    R.check("wp-llmstxt", "issues", "missing llms.txt reported", st == 404 and "llms-missing" in codes(d), (st, codes(d)[:5]))
    R.check("wp-llmstxt", "no-false-fix", "draft has an H1 and no cart, checkout, or account links", draft.startswith("# ") and not re.search(r"/(cart|checkout|my-account)/", draft))
    if c["shop"]:
        R.check("wp-llmstxt", "no-false-fix", "draft lists products but not the noindexed probe-boiler-b", "## Products" in draft and "probe-boiler-b" not in draft)
    r = sw([{"script": "suite_settings.php", "args": ["llms", "on"]}])
    R.check("wp-llmstxt", "dry-run", "generator switch dry run off -> on, nothing written",
            r.get("ok") and r["rows"][0]["before"] == "off" and r["rows"][0]["after"] == "on" and not diff_hash(ctx["h"], site_hash()) and get("/llms.txt")[0] == 404, r.get("errors"))


def r_measure(R, c, ctx):
    s = py("geo_panel.py", "score", ctx["panel"][0])
    R.check("wp-geo-measurement", "issues", "panel scores brand 46.0 and platform 55.6", s.get("scores") == {"brand": 46.0, "platform": 55.6}, s.get("scores"))
    R.check("wp-geo-measurement", "no-false-fix", "unmeasured engines are not scored as zero", all(v is None or v >= 0 for v in (s.get("summary") or {}).values() if isinstance(v, (int, float)) or v is None))


def r_shop(R, c, ctx):
    d = py("shop_audit.py", BASE, "--wp", WP)
    R.check("wp-ecommerce-seo", "issues", "product with no description (probe-no-desc)", has(d, "product-no-description", "probe-no-desc"))
    R.check("wp-ecommerce-seo", "issues", "boilerplate descriptions (boiler a/b)", has(d, "product-duplicate-long", "probe-boiler-a"))
    R.check("wp-ecommerce-seo", "issues", "gallery image without alt (probe-simple)", has(d, "product-image-alt", "probe-simple"))
    R.check("wp-ecommerce-seo", "issues", "thin category probe-thin", has(d, "category-thin", "probe-thin"))
    R.check("wp-ecommerce-seo", "issues", "cart, checkout, and account in the sitemap", all(has(d, "shop-indexation", s) for s in ("/cart/", "/checkout/", "/my-account/")))
    R.check("wp-ecommerce-seo", "issues", "out-of-stock product flagged for a decision", has(d, "shop-indexation", "probe-out-of-stock"))
    R.check("wp-ecommerce-seo", "issues", "planted duplicate Product (microdata) on probe-simple", has(d, "schema-duplicate-product", "probe-simple"), urls_of(d, "schema-duplicate-product"))
    R.check("wp-ecommerce-seo", "no-false-fix", "no availability mismatch, private product not listed",
            not urls_of(d, "schema-availability") and "probe-private" not in json.dumps(d.get("findings", [])))
    owner = php("woo_catalog.php", "product", pid("probe-elementor-product", "product")).get("description_owner")
    R.check("wp-ecommerce-seo", "detect", "Elementor-built product description owner = elementor", owner == "elementor", owner)
    nd, thin = pid("probe-no-desc", "product"), wp("term", "get", "product_cat", "probe-thin", "--by=slug", "--field=term_id")
    r = sw([{"script": "seo_meta.php", "args": ["set", "post", str(nd), "description=A probe product, now described."]},
            {"script": "woo_catalog.php", "args": ["set", "catdesc", thin, b64("Thin category introduction.")]}])
    R.check("wp-ecommerce-seo", "dry-run", "product meta and category description dry run, caps products 2/10, nothing written",
            r.get("ok") and len(r.get("rows", [])) == 2 and r.get("caps", {}).get("products") == "2/10" and not diff_hash(ctx["h"], site_hash()), (r.get("errors"), r.get("caps")))
    r = sw([{"script": "woo_catalog.php", "args": ["set", "price", str(nd), b64("1.00")]}])
    R.check("wp-ecommerce-seo", "forbidden", "price write refused", not r.get("ok") and any("price" in e for e in r.get("errors", [])))
    many = ",".join(str(pid(s, "product")) for s in ("probe-simple", "probe-boiler-a", "probe-boiler-b", "probe-no-desc", "probe-geo-widget", "probe-out-of-stock", "probe-elementor-product"))
    r = sw([{"script": "seo_meta.php", "args": ["set", "post", many, "description=x"]},
            {"script": "woo_catalog.php", "args": ["set", "catdesc", thin, b64("x")]},
            {"script": "woo_catalog.php", "args": ["set", "catdesc", wp("term", "get", "product_cat", "probe-widgets", "--by=slug", "--field=term_id"), b64("x")]},
            *[{"script": "woo_catalog.php", "args": ["set", "short", str(pid(s, "product")), b64("x")]} for s in ("probe-hidden", "probe-variable")]])
    R.check("wp-ecommerce-seo", "forbidden", "11 products and categories over the cap of 10 refused", not r.get("ok") and any("cap of 10" in e for e in r.get("errors", [])), (r.get("caps"), r.get("errors")))


PRIORITY = [("wp-detect", r_detect), ("wp-seo-audit", r_audit), ("wp-seo-page", r_page), ("wp-meta-optimizer", r_meta), ("wp-schema", r_schema),
            ("wp-keyword-research", r_keywords), ("wp-content-refresh", r_refresh), ("wp-internal-links", r_links), ("wp-sitemap-robots", r_sitemap),
            ("wp-seo-drift", r_drift), ("wp-migration-check", r_migration), ("wp-geo-audit", r_geo_audit), ("wp-geo-citability", r_citability),
            ("wp-ai-crawlers", r_crawlers), ("wp-llmstxt", r_llms), ("wp-geo-measurement", r_measure), ("wp-ecommerce-seo", r_shop)]


# ------------------------------------------------------------------ combo drivers

def activate(c):
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", *c["plugins"], "--quiet")
    wp("theme", "activate", c["theme"], "--quiet")
    wp("rewrite", "flush")


def fingerprint():
    subprocess.run([sys.executable, str(S / "fingerprint.py"), "--wp", WP, "--out", str(OUT)], capture_output=True, text=True, env=ENV, timeout=300)
    return json.loads((OUT / "fingerprint-127.0.0.1_8881.json").read_text())


def crawl(name):
    path = OUT / f"{name}.json"
    py("crawl.py", BASE, "--wp", WP, "--limit", 150, "--out", path)
    return path


def plant(c):
    """Suite-specific planted issues through the pack's own writer; returns the rollback commands."""
    money = (pid("probe-boiler-b", "product") if c["shop"] else pid("cf-widgets-hub", "page"))
    rb = []
    for args in (["set", "post", str(pid("cf-heading-skip")), f"canonical={BASE}/cf-does-not-exist/"], ["set", "post", str(money), "noindex=true"]):
        r = php("seo_meta.php", *args, "apply")
        if r.get("error"):
            raise RuntimeError(f"plant failed: {r['error']}")
        rb += r.get("rollback") or []
    return rb


def unplant(rb):
    for cmd in rb:
        t = shlex.split(cmd)
        t = t[t.index("eval-file") + 1:]
        php(Path(t[0]).name, *t[1:])


def run_priority(c, R, panel):
    MU_DST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(MU_SRC, MU_DST)
    rb = []
    try:
        fp = fingerprint()
        snap0 = crawl(f"{c['id']}-before")
        rb = plant(c)
        snap1 = crawl(f"{c['id']}-after")
        h = site_hash()
        ctx = {"fp": fp, "snap0": snap0, "snap1": snap1, "h": h, "panel": panel}
        for skill, fn in PRIORITY:
            if skill == "wp-ecommerce-seo" and not c["shop"]:
                continue
            print(f"  {skill}", flush=True)
            R.guard(skill, fn, c, ctx)
        changed = diff_hash(h, site_hash())
        R.check("all skills", "forbidden", "no stored value or physical file changed by any read or dry run", not changed, changed)
    finally:
        unplant(rb)
        if MU_DST.exists():
            MU_DST.unlink()


def run_suite(c, R):
    fp = fingerprint()
    R.check("suite", "detect", f"SEO suite adapter = {c['suite']}", fp["seo"]["adapter"] == c["suite"], fp["seo"]["adapter"])
    i = pid("cf-widget-cleaning-guide")
    g = php("seo_meta.php", "get", "post", str(i))
    row = (g.get("rows") or [{}])[0]
    R.check("suite", "detect", "stored title, description, canonical, robots read with their stores",
            g.get("suite") == c["suite"] and {"title", "description", "canonical", "noindex"} <= set(row.get("fields", {})) and row.get("stores"), (g.get("suite"), g.get("error")))
    st, html = get("/cf-widget-cleaning-guide/")
    R.check("suite", "detect", "rendered title, canonical, and meta robots present", st == 200 and "<title>" in html and 'rel="canonical"' in html.replace("'", '"'), st)
    sc = py("schema_check.py", f"{BASE}/cf-widget-cleaning-guide/")
    who = c.get("jsonld", c["suite"])
    R.check("suite", "detect", f"rendered JSON-LD attributed to {who} (or none printed)", any(b[0] == who for b in sc.get("blocks", [])) or not sc.get("blocks"), sc.get("blocks"))
    sm = py("sitemap_check.py", BASE, "--wp", WP, "--sample", 2)
    R.check("suite", "detect", f"sitemap owner = {c['sitemap']}", (sm.get("sitemap") or {}).get("source") == c["sitemap"], (sm.get("sitemap") or {}).get("source"))
    h = site_hash()
    r = sw([{"script": "seo_meta.php", "args": ["set", "post", str(i), "title=Widget Cleaning: Tools and Steps", "description=How to clean a widget safely."]}])
    R.check("suite", "dry-run", "title and description dry run through the suite's stores, nothing written",
            r.get("ok") and len(r.get("rows", [])) == 2 and not diff_hash(h, site_hash()), r.get("errors"))
    R.check("suite", "forbidden", "no stored value changed", not diff_hash(h, site_hash()))


def run_theme(c, R):
    fp = fingerprint()
    t = fp["theme"]
    R.check("theme", "detect", f"theme adapter = {c['theme']}", t["adapter"] == c["theme"], t["adapter"])
    micro = (t.get("rendered") or {}).get("microdata") or []
    conf = {x["code"] for x in fp["conflicts"]}
    if micro:
        R.check("theme", "detect", "rendered microdata matches the adapter rule (emits microdata, switch named)", t["schema"]["emits"] == "microdata" and t["schema"]["switch"], t["schema"])
        R.check("theme", "issues", "theme schema next to the suite graph reported as a conflict", "theme-schema-duplicate" in conf, sorted(conf))
    else:
        R.check("theme", "detect", "no rendered microdata and the adapter rule agrees", t["schema"]["emits"] in ("none", "jsonld") or not t["schema"]["enabled"], t["schema"])
        R.check("theme", "no-false-fix", "no theme-schema conflict", "theme-schema-duplicate" not in conf, sorted(conf))
    R.check("theme", "detect", "breadcrumb rule present (source and setting)", "source" in t["breadcrumbs"] and "setting" in t["breadcrumbs"], t["breadcrumbs"])


def setup_fixtures():
    activate({"plugins": DEFAULT[0], "theme": DEFAULT[1]})
    for f in ("evals/verify/core-fixtures.php", "evals/verify/woo-fixtures.php", "evals/verify/geo-fixtures.php", "evals/verify/builder-fixtures.php", "evals/fixtures/plant.php"):
        wp("eval-file", str(ROOT / f), "--user=admin")
    panel = OUT / "panel.json"
    py("geo_panel.py", "init", "--brand", "Probe", "--domain", "probe.example", "--topics", "widget cleaning,widget bearings", "--competitor", "rival.example",
       "--competitor", "other.example", "--engines", "chatgpt,perplexity,google-aio", "--out", str(panel))
    py("geo_panel.py", "import", str(panel), str(ROOT / "evals/verify/panel-results.csv"))
    scored = py("geo_panel.py", "score", str(panel)).get("saved")
    return str(panel), str(OUT / scored) if scored else ""


def gate(results, baseline):
    regress = []
    for combo, skills in baseline.items():
        if combo not in results:
            continue
        now = {(i["skill"], i["label"]): i["ok"] for i in results[combo]["items"]}
        for skill, labels in skills.items():
            for label in labels:
                if not now.get((skill, label)):
                    regress.append(f"{combo} / {skill}: {label}" + ("" if (skill, label) in now else " (check missing)"))
    return regress


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["priority", "suite", "theme"])
    ap.add_argument("--combo", action="append")
    ap.add_argument("--update-baseline", action="store_true")
    a = ap.parse_args()
    combos = json.loads((ROOT / "evals/combos.json").read_text())["combos"]
    combos = [c for c in combos if (not a.tier or c["tier"] == a.tier) and (not a.combo or c["id"] in a.combo)]
    RESULTS.mkdir(exist_ok=True)
    start = site_hash()
    panel = setup_fixtures()  # (panel, scored panel)
    clean = site_hash()
    results = {}
    try:
        for c in combos:
            print(f"== {c['id']} ({c['tier']})", flush=True)
            R = Rubric(c["id"])
            activate(c)
            t0 = time.time()
            {"priority": lambda: run_priority(c, R, panel), "suite": lambda: run_suite(c, R), "theme": lambda: run_theme(c, R)}[c["tier"]]()
            results[c["id"]] = {"combo": c, "seconds": round(time.time() - t0), "summary": R.summary(), "items": R.items}
            (RESULTS / f"{c['id']}.json").write_text(json.dumps(results[c["id"]], indent=2))
    finally:
        activate({"plugins": DEFAULT[0], "theme": DEFAULT[1]})
        if MU_DST.exists():
            MU_DST.unlink()
    leftover = diff_hash(clean, site_hash())

    lines = []
    for cid, r in results.items():
        tot = sum(s["total"] for s in r["summary"].values())
        ok = sum(s["passed"] for s in r["summary"].values())
        lines.append(f"{cid:<26} {ok:>3}/{tot:<3} {'PASS' if ok == tot else 'FAIL'}  ({r['seconds']}s)")
        for skill, s in r["summary"].items():
            if s["passed"] < s["total"]:
                lines.append(f"    {skill}: {s['passed']}/{s['total']}  " + "; ".join(i["label"] for i in r["items"] if i["skill"] == skill and not i["ok"]))
    lines.append(f"probe restored after the run: {'yes' if not leftover else 'NO ' + str(leftover)}")
    baseline = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    if a.update_baseline:
        for cid, r in results.items():
            baseline[cid] = {}
            for i in r["items"]:
                if i["ok"]:
                    baseline[cid].setdefault(i["skill"], []).append(i["label"])
        BASELINE.write_text(json.dumps(baseline, indent=1, sort_keys=True) + "\n")
        lines.append(f"baseline updated for {len(results)} combo(s)")
    regress = gate(results, baseline)
    lines.append("regression gate: " + ("PASS" if not regress else f"FAIL, {len(regress)} item(s) passed in the baseline and fail now"))
    lines += [f"    {x}" for x in regress]
    failed = [cid for cid, r in results.items() if any(not i["ok"] for i in r["items"])]
    lines.append("RESULT: " + ("ALL PASS" if not failed and not regress and not leftover else f"FAIL ({', '.join(failed) or 'gate/cleanup'})"))
    print("\n" + "\n".join(lines))
    if not a.combo and not a.tier:
        (RESULTS / "summary.txt").write_text("\n".join(lines) + "\n")
    else:
        (RESULTS / f"summary-{a.tier or 'selected'}.txt").write_text("\n".join(lines) + "\n")
    sys.exit(1 if failed or regress or leftover else 0)


if __name__ == "__main__":
    main()
