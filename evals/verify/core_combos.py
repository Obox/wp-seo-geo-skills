#!/usr/bin/env python3
"""Phase 3 acceptance: run every core skill's scripts on two stack combos of the probe site and check the planted
fixture issues (core-fixtures.php, woo-fixtures.php) are found on both.

  python3 evals/verify/core_combos.py            # writes evals/verify/results/core-combos.txt

Combo A: Rank Math + WooCommerce + Elementor + Hello Elementor.
Combo B: Yoast SEO + WooCommerce + Astra (no Elementor).
Leaves combo A active afterwards.
"""
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts"
SITE = ROOT / "evals/sites/probe"
BASE = "http://127.0.0.1:8881"
WP = f"wp --path={SITE}"
DATA = ROOT / "evals/verify/data"
ENV = dict(os.environ, WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
OUT = tempfile.mkdtemp(prefix="wsg-combos-")
ENV["WP_SEO_GEO_DIR"] = OUT

COMBOS = [
    ("A: Rank Math + Elementor + Hello", ["seo-by-rank-math", "elementor"], "hello-elementor", "rankmath"),
    ("B: Yoast + Astra", ["wordpress-seo"], "astra", "yoast"),
]

lines, failures = [], []


def log(s=""):
    print(s)
    lines.append(s)


def wp(*args):
    return subprocess.run(shlex.split(WP) + list(args), capture_output=True, text=True, env=ENV).stdout


def py(script, *args, timeout=900):
    p = subprocess.run([sys.executable, str(S / script)] + [str(a) for a in args], capture_output=True, text=True, env=ENV, timeout=timeout, cwd=OUT)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"_raw": p.stdout[-2000:], "_err": p.stderr[-2000:]}


def php(script, *args):
    out = wp("eval-file", str(S / script), *args)
    return json.loads(out.split("-----BEGIN WP-SEO-GEO RESULT-----", 1)[1].split("-----END WP-SEO-GEO RESULT-----", 1)[0])


def expect(label, ok, detail=""):
    log(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  ({detail})" if detail else ""))
    if not ok:
        failures.append(f"{combo_name}: {label}")


def codes(findings):
    return [f.get("code") for f in findings]


def urls_of(findings, code):
    out = []
    for f in findings:
        if f.get("code") == code:
            u = f.get("url")
            out += u if isinstance(u, list) else [u]
    return [str(u) for u in out]


for combo_name, plugins, theme, suite in COMBOS:
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", "woocommerce", *plugins, "--quiet")
    wp("theme", "activate", theme, "--quiet")
    log(f"== {combo_name}")

    subprocess.run([sys.executable, str(S / "fingerprint.py"), "--wp", WP, "--out", OUT], capture_output=True, text=True, env=ENV)
    fpj = json.loads(Path(OUT, "fingerprint-127.0.0.1_8881.json").read_text())
    log(f"  stack: seo={fpj.get('seo', {}).get('adapter')} theme={fpj.get('theme', {}).get('adapter')} product_schema_owner={fpj.get('woocommerce', {}).get('product_schema_owner')}")
    expect("wp-detect: suite adapter", fpj.get("seo", {}).get("adapter") == suite, fpj.get("seo", {}).get("adapter"))

    snap_path = Path(OUT, f"snap-{suite}.json")
    py("crawl.py", BASE, "--wp", WP, "--limit", 120, "--out", snap_path)
    snap = json.loads(snap_path.read_text())
    log(f"  crawl: {len(snap['pages'])} pages, sitemap source {snap['sitemap'].get('source')}")

    # wp-seo-audit
    sa = py("site_audit.py", snap_path, "--wp", WP)
    c = codes(sa.get("findings", []))
    log(f"  site_audit: {sa.get('summary')}")
    expect("wp-seo-audit: duplicate titles", "title-duplicate" in c)
    expect("wp-seo-audit: broken internal link", "link-broken" in c)
    expect("wp-seo-audit: multiple H1", "h1-multiple" in c)
    expect("wp-seo-audit: image alt", "image-alt" in c)
    expect("wp-seo-audit: no blog-public-off on a public site", "blog-public-off" not in c)

    # wp-meta-optimizer
    ma = py("meta_audit.py", snap_path, "--gsc", DATA / "gsc-pages.csv")
    mc = codes(ma.get("findings", []))
    expect("wp-meta-optimizer: duplicate title cf-duplicate-a/b", any("cf-duplicate" in u for u in urls_of(ma["findings"], "title-duplicate")))
    expect("wp-meta-optimizer: low CTR page flagged", any("cf-orphan-widget-care" in u for u in urls_of(ma["findings"], "ctr-low")))
    expect("wp-meta-optimizer: stored-vs-template counted", isinstance(ma.get("sources"), dict), str(ma.get("sources")))
    if theme == "hello-elementor":
        expect("wp-meta-optimizer: Hello duplicate description found", "description-multiple" in mc)
    else:
        expect("wp-meta-optimizer: no duplicate description without Hello", "description-multiple" not in mc)

    # wp-seo-page
    pc = py("page_check.py", f"{BASE}/cf-two-h1/", "--wp", WP)
    chk = {x["id"]: x for x in pc.get("checks", [])}
    expect("wp-seo-page: several H1s", chk.get("h1", {}).get("status") in ("warn", "fail"), chk.get("h1", {}).get("detail"))
    expect("wp-seo-page: H1 owner names content", chk.get("h1-owner", {}).get("owner") == "content")
    expect("wp-seo-page: image alt", chk.get("image-alt", {}).get("status") in ("warn", "fail"))
    pc2 = py("page_check.py", f"{BASE}/cf-heading-skip/")
    chk2 = {x["id"]: x for x in pc2.get("checks", [])}
    expect("wp-seo-page: heading skip", chk2.get("heading-order", {}).get("status") in ("warn", "fail"))
    pc3 = py("page_check.py", f"{BASE}/product/probe-simple/", "--wp", WP)
    chk3 = {x["id"]: x for x in pc3.get("checks", [])}
    expect("wp-seo-page: product gallery alt", chk3.get("product-image-alt", {}).get("status") in ("warn", "fail"), chk3.get("product-image-alt", {}).get("detail"))
    expect("wp-seo-page: product schema owner reported", "product-schema-owner" in chk3, chk3.get("product-schema-owner", {}).get("detail"))

    # wp-schema
    sc = py("schema_check.py", f"{BASE}/product/probe-simple/")
    emit = [b[0] for b in sc.get("blocks", [])]
    prod = [e for e in sc.get("entities", []) if "Product" in e["types"] and not e["nested_in"]]
    log(f"  schema_check product: blocks {sc.get('blocks')}")
    expect("wp-schema: exactly one Product entity", len(prod) == 1, f"{len(prod)} from {[e['emitter'] for e in prod]}")
    dup = [f for f in sc.get("findings", []) if f.get("code") == "duplicate-entity"]
    if suite == "yoast":
        expect("wp-schema: Yoast + WooCommerce duplicate BreadcrumbList found", any("BreadcrumbList" in f["title"] for f in dup), [f["title"] for f in dup])
    else:
        expect("wp-schema: no duplicate entities under Rank Math", not dup, [f["title"] for f in dup])

    # wp-keyword-research
    km = py("keyword_map.py", snap_path, "--keywords", DATA / "keywords.csv", "--gsc", DATA / "gsc.csv")
    kc = codes(km.get("findings", []))
    expect("wp-keyword-research: GSC cannibalization", "cannibalization-gsc" in kc)
    expect("wp-keyword-research: striking distance", "striking-distance" in kc)
    expect("wp-keyword-research: clusters mapped", any(m.get("mapped_url") for m in km.get("mapping", [])))

    # wp-content-refresh
    cb = py("content_brief.py", f"{BASE}/cf-stale-2023/", "--wp", WP, "--gsc", DATA / "gsc.csv")
    expect("wp-content-refresh: stale year found", "2023" in json.dumps(cb.get("staleness")), str(cb.get("staleness"))[:120])
    expect("wp-content-refresh: writable blocks edit path", (cb.get("builder") or {}).get("writable") is True, (cb.get("builder") or {}).get("format"))
    expect("wp-content-refresh: dated sentences located", any(d.get("in_stored_content") for d in cb.get("editable_dated_text") or []))

    # wp-internal-links
    lg = py("link_graph.py", snap_path)
    expect("wp-internal-links: orphan cf-orphan-widget-care", any("cf-orphan-widget-care" in u for u in urls_of(lg["findings"], "orphan")))
    expect("wp-internal-links: broken /cf-does-not-exist/", any("cf-does-not-exist" in u for u in urls_of(lg["findings"], "broken")))
    expect("wp-internal-links: redirecting ?p= link", any("?p=" in u for u in urls_of(lg["findings"], "redirect")))
    expect("wp-internal-links: generic anchor", "anchor-generic" in codes(lg["findings"]))

    # wp-sitemap-robots
    sm = py("sitemap_check.py", BASE, "--wp", WP, "--sample", 3)
    smc = codes(sm.get("findings", []))
    src = (sm.get("sitemap") or {}).get("source")
    expect("wp-sitemap-robots: sitemap generator is the suite", src == suite, src)
    expect("wp-sitemap-robots: no block-all", "robots-block-all" not in smc)
    expect("wp-sitemap-robots: cart/checkout handling reported", "shop-indexation" in smc or "sitemap-noindex" in smc, [x for x in smc if x.startswith(("shop", "sitemap"))][:6])

    # wp-seo-drift
    chk_path, url_file = Path(OUT, f"check-{suite}.json"), Path(OUT, f"urls-{suite}.txt")
    url_file.write_text("\n".join(p["url"] for p in snap["pages"]))
    py("crawl.py", BASE, "--wp", WP, "--urls", url_file, "--out", chk_path)
    dr = py("drift.py", "compare", snap_path, chk_path)
    serious = [f for f in dr.get("findings", []) if f["severity"] in ("critical", "high")]
    expect("wp-seo-drift: no serious drift between two unchanged runs", not serious, [(f["code"], f.get("url")) for f in serious][:4])

    # wp-migration-check
    mg = php("migration_check.php", "compare", "200", "all")
    expect("wp-migration-check: compare runs with one active suite", mg.get("active") == suite, str(mg.get("counts")))
    log()

wp("plugin", "deactivate", "--all", "--quiet")
wp("plugin", "activate", "woocommerce", "seo-by-rank-math", "elementor", "--quiet")
wp("theme", "activate", "hello-elementor", "--quiet")

log(f"== {len(failures)} failure(s)")
for f in failures:
    log(f"  {f}")
(ROOT / "evals/verify/results/core-combos.txt").write_text("\n".join(lines) + "\n")
sys.exit(1 if failures else 0)
