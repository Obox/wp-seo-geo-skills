#!/usr/bin/env python3
"""Phase 3 acceptance for wp-ecommerce-seo: run shop_audit.py (WP-CLI and URL-only) on two stack combos of the probe
shop and check the planted woo-fixtures.php issues are found, then exercise the guarded write paths without applying.

  python3 evals/verify/ecommerce_combos.py        # writes evals/verify/results/ecommerce-combos.txt

Combo A: Rank Math + WooCommerce + Elementor + Hello Elementor.
Combo B: Yoast SEO + WooCommerce + Astra.
Also: a temporary mu-plugin printing theme-style Product microdata (duplicate Product), WooCommerce coming soon mode
switched on for one run, and WooCommerce with no suite, Hello Elementor, one row of products per page, and a mu-plugin
canonicalizing page 2 to page 1 (facets and pagination). Everything is restored afterwards. Leaves combo A active.
"""
import base64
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
ENV = dict(os.environ, WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
OUT = tempfile.mkdtemp(prefix="wsg-shop-")
MU = SITE / "wp-content/mu-plugins/wsg-eval-microdata.php"

COMBOS = [
    ("A: Rank Math + Elementor + Hello", ["seo-by-rank-math", "elementor"], "hello-elementor", "rankmath"),
    ("B: Yoast + Astra", ["wordpress-seo"], "astra", "woocommerce"),
]

lines, failures = [], []
combo_name = ""


def log(s=""):
    print(s)
    lines.append(s)


def wp(*args):
    return subprocess.run(shlex.split(WP) + list(args), capture_output=True, text=True, env=ENV).stdout


def php(script, *args):
    out = wp("eval-file", str(S / script), *args)
    return json.loads(out.split("-----BEGIN WP-SEO-GEO RESULT-----", 1)[1].split("-----END WP-SEO-GEO RESULT-----", 1)[0])


def audit(*extra):
    p = subprocess.run([sys.executable, str(S / "shop_audit.py"), BASE, *extra], capture_output=True, text=True, env=ENV, cwd=OUT, timeout=900)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"findings": [], "_err": p.stderr[-1500:]}


def expect(label, ok, detail=""):
    log(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  ({detail})" if detail else ""))
    if not ok:
        failures.append(f"{combo_name}: {label}")


def urls(d, code):
    out = []
    for f in d.get("findings", []):
        if f.get("code") == code:
            u = f.get("url")
            out += u if isinstance(u, list) else [u]
    return [str(u) for u in out]


def has(d, code, part):
    return any(part in u for u in urls(d, code))


def sample_row(d, part):
    return next((s for s in d.get("schema_sample", []) if part in s["url"]), {})


def content_checks(d, mode):
    expect(f"{mode}: no description (probe-no-desc)", has(d, "product-no-description", "probe-no-desc"))
    expect(f"{mode}: duplicate long description (boiler a/b)", has(d, "product-duplicate-long", "probe-boiler-a") and has(d, "product-duplicate-long", "probe-boiler-b"))
    expect(f"{mode}: duplicate short description (boiler a/b)", has(d, "product-duplicate-short", "probe-boiler-a"))
    expect(f"{mode}: gallery image without alt (probe-simple)", has(d, "product-image-alt", "probe-simple"))
    expect(f"{mode}: thin category probe-thin", has(d, "category-thin", "probe-thin"))
    expect(f"{mode}: cart, checkout, account in sitemap", all(has(d, "shop-indexation", s) for s in ("/cart/", "/checkout/", "/my-account/")))
    expect(f"{mode}: facets canonical or noindex", d.get("facets") and all(f["handled"] for f in d["facets"]), len(d.get("facets") or []))
    oos = sample_row(d, "probe-out-of-stock")
    expect(f"{mode}: out-of-stock Offer says OutOfStock", oos.get("availability") == ["OutOfStock"], oos.get("availability"))
    expect(f"{mode}: no schema-availability mismatch", not urls(d, "schema-availability"))


try:
    for combo_name, plugins, theme, owner in COMBOS:
        wp("plugin", "deactivate", "--all", "--quiet")
        wp("plugin", "activate", "woocommerce", *plugins, "--quiet")
        wp("theme", "activate", theme, "--quiet")
        log(f"== {combo_name}")

        d = audit("--wp", WP)
        log(f"  shop_audit --wp: {d.get('summary')} stats={d.get('stats')}")
        content_checks(d, "wp-cli")
        expect("wp-cli: empty category uncategorized", has(d, "category-empty", "uncategorized"))
        expect("wp-cli: out-of-stock and hidden flagged for a decision", has(d, "shop-indexation", "probe-out-of-stock") and has(d, "shop-indexation", "probe-hidden"))
        expect("wp-cli: private product not in the catalog sample", not any("probe-private" in json.dumps(f) for f in d.get("findings", [])))
        expect("wp-cli: variation URL canonical ok", not urls(d, "variation-canonical"))
        emitters = {k for s in d.get("schema_sample", []) for k in (s.get("product_emitters") or {})}
        expect(f"wp-cli: single Product owner ({owner})", emitters == {owner} and not urls(d, "schema-duplicate-product"), sorted(emitters))
        expect("wp-cli: meta sources counted", bool(d.get("meta_sources")), d.get("meta_sources"))

        u = audit()
        log(f"  shop_audit URL-only: {u.get('summary')}")
        content_checks(u, "url-only")
        expect("url-only: private product not listed (Store API)", not any("probe-private" in json.dumps(f) for f in u.get("findings", [])))
        expect("url-only: gaps listed in not_checked", any("WP-CLI" in n for n in u.get("not_checked", [])), len(u.get("not_checked", [])))

    # Duplicate Product: theme-style microdata on top of the suite's JSON-LD (combo B active)
    combo_name = "B + theme microdata"
    log(f"== {combo_name}")
    MU.parent.mkdir(parents=True, exist_ok=True)
    MU.write_text("<?php\nadd_action( 'wp_footer', function () { if ( function_exists( 'is_product' ) && is_product() ) { echo '<div itemscope itemtype=\"https://schema.org/Product\"><meta itemprop=\"name\" content=\"x\"></div>'; } } );\n")
    d = audit("--wp", WP, "--sample", "2")
    expect("duplicate Product (JSON-LD + microdata) found", bool(urls(d, "schema-duplicate-product")), [f.get("evidence") for f in d["findings"] if f.get("code") == "schema-duplicate-product"][:1])
    MU.unlink()

    # Coming soon mode
    combo_name = "B + coming soon"
    log(f"== {combo_name}")
    before = wp("option", "get", "woocommerce_coming_soon").strip() or "no"
    wp("option", "update", "woocommerce_coming_soon", "yes")
    d = audit("--wp", WP, "--sample", "1")
    u = audit("--sample", "1")
    wp("option", "update", "woocommerce_coming_soon", before)
    expect("wp-cli: coming soon is critical", "coming-soon" in [f["code"] for f in d.get("findings", []) if f["severity"] == "critical"])
    expect("url-only: coming soon detected", "coming-soon" in [f.get("code") for f in u.get("findings", [])])
    expect("option restored", wp("option", "get", "woocommerce_coming_soon").strip() == before, before)

    # No suite: core prints no canonical on archives, so facets are indexable. One row of products per page so
    # /page/2/ exists, and a mu-plugin that points page 2's canonical at page 1.
    combo_name = "No suite + paged + bad canonical"
    log(f"== {combo_name}")
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", "woocommerce", "--quiet")
    wp("theme", "activate", "hello-elementor", "--quiet")  # Astra overrides products per page with its own setting
    rows_before = wp("option", "get", "woocommerce_catalog_rows").strip() or "4"
    wp("option", "update", "woocommerce_catalog_rows", "1")
    MU.write_text("<?php\nadd_action( 'wp_head', function () { if ( is_paged() && ( is_shop() || is_product_category() ) ) { echo '<link rel=\"canonical\" href=\"' . esc_url( is_shop() ? wc_get_page_permalink( 'shop' ) : get_term_link( get_queried_object() ) ) . '\">'; } } );\n")
    d = audit("--wp", WP, "--sample", "1")
    MU.unlink()
    wp("option", "update", "woocommerce_catalog_rows", rows_before)
    expect("facets indexable without a suite", len(urls(d, "facet-indexable")) == 6, len(urls(d, "facet-indexable")))
    expect("page 2 canonical to page 1 found", any("/page/2/" in u for u in urls(d, "pagination-canonical")), d.get("pagination"))
    expect("Product owner is WooCommerce", {k for s in d.get("schema_sample", []) for k in (s.get("product_emitters") or {})} == {"woocommerce"})
    expect("catalog rows restored", wp("option", "get", "woocommerce_catalog_rows").strip() == rows_before, rows_before)
    wp("plugin", "activate", "wordpress-seo", "--quiet")
    wp("theme", "activate", "astra", "--quiet")

    # Write paths (dry run only) and refusals, under combo B
    combo_name = "writes"
    log(f"== {combo_name} (dry run, nothing applied)")
    r = php("seo_meta.php", "set", "post", "102", "title=Probe No Desc | Buy online", "description=Probe product with a written description.")
    expect("seo_meta product title/description dry run", r.get("mode") == "dry-run" and r.get("suite") == "yoast", f"{r.get('mode')} {r.get('suite')}")
    r = php("seo_meta.php", "set", "term", "19", "description=Thin category intro.")
    expect("seo_meta product_cat dry run", r.get("mode") == "dry-run", r.get("mode"))
    ids = ",".join(str(i) for i in (13, 15, 16, 78, 100, 101, 102, 13, 15, 16, 78))
    r = php("seo_meta.php", "set", "post", ids, "title=x")
    expect("product batch over 10 refused", "batch cap of 10" in str(r.get("error")), r.get("error"))
    txt = "b64:" + base64.b64encode(b"A distinct short description for boiler A.").decode()
    r = php("woo_catalog.php", "set", "short", "100", txt)
    expect("short description dry run", r.get("mode") == "dry-run" and r["rows"][0]["before"].startswith("Made from premium"), r.get("mode"))
    r = php("woo_catalog.php", "set", "price", "100", "b64:" + base64.b64encode(b"1").decode())
    expect("price write refused", "never" in str(r.get("error")), str(r.get("error"))[:80])
    edits = "b64:" + base64.b64encode(json.dumps([{"op": "set_alt", "attachment_id": 77, "alt": "Probe widget gallery view"}]).encode()).decode()
    r = php("builder_content.php", "edit", "13", edits)
    expect("gallery alt dry run", r.get("mode") == "dry-run" and any(x.get("op") == "set_alt" for x in r.get("rows", [])), r.get("mode"))
    expect("alt still empty after dry run", wp("post", "meta", "get", "77", "_wp_attachment_image_alt").strip() == "")
finally:
    if MU.exists():
        MU.unlink()
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", "woocommerce", "seo-by-rank-math", "elementor", "--quiet")
    wp("theme", "activate", "hello-elementor", "--quiet")

log()
log(f"{'ALL PASS' if not failures else str(len(failures)) + ' FAILURES'}")
for f in failures:
    log(f"  - {f}")
res = ROOT / "evals/verify/results/ecommerce-combos.txt"
res.write_text("\n".join(lines) + "\n")
sys.exit(1 if failures else 0)
