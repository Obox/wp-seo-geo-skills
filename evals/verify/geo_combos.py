#!/usr/bin/env python3
"""Phase 3 acceptance for the GEO skills (wp-geo-citability, wp-ai-crawlers, wp-llmstxt, wp-geo-audit,
wp-geo-measurement) on two stack combos of the probe site, plus the AIOSEO robots and llms write paths.

  python3 evals/verify/geo_combos.py        # writes evals/verify/results/geo-combos.txt

Combo A: Rank Math + WooCommerce + Elementor + Hello Elementor (robots editor write and rollback, llms module on/off).
Combo B: Yoast SEO + WooCommerce + Elementor + Astra (robots write refused, Yoast llms.txt physical file on/off).
Combo C: AIOSEO + WooCommerce + Hello Elementor (robots rules write and rollback, llms dry run).
Fixtures: geo-fixtures.php (strong and weak posts, a product with FAQ/comparison/specs, an Elementor page).
Everything written is rolled back and checked. Leaves combo A active.
"""
import base64
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts"
SITE = ROOT / "evals/sites/probe"
BASE = "http://127.0.0.1:8881"
WP = f"wp --path={SITE}"
ENV = dict(os.environ, WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
OUT = tempfile.mkdtemp(prefix="wsg-geo-")
LLMS_FILE = SITE / "llms.txt"

COMBOS = [
    ("A: Rank Math + Elementor + Hello", ["seo-by-rank-math", "elementor"], "hello-elementor"),
    ("B: Yoast + Elementor + Astra", ["wordpress-seo", "elementor"], "astra"),
]

lines, failures = [], []
combo_name = ""


def log(s=""):
    print(s)
    lines.append(s)


def expect(label, ok, detail=""):
    log(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  ({detail})" if detail not in ("", None) else ""))
    if not ok:
        failures.append(f"{combo_name}: {label}")


def wp(*args):
    return subprocess.run(shlex.split(WP) + list(args), capture_output=True, text=True, env=ENV).stdout


def php(script, *args):
    out = wp("eval-file", str(S / script), *args)
    return json.loads(out.split("-----BEGIN WP-SEO-GEO RESULT-----", 1)[1].split("-----END WP-SEO-GEO RESULT-----", 1)[0])


def py(script, *args):
    p = subprocess.run([sys.executable, str(S / script), *args], capture_output=True, text=True, env=ENV, cwd=OUT, timeout=900)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"_err": p.stderr[-1500:], "findings": []}


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, "", dict(e.headers)


def codes(d):
    return [f.get("code") for f in d.get("findings", [])]


def b64(s):
    return "b64:" + base64.b64encode(s.encode()).decode()


def page(d, part):
    return next((p for p in d.get("pages", []) if part in (p.get("url") or "")), {})


def citability_checks():
    d = py("citability.py", f"{BASE}/cf-geo-strong/", f"{BASE}/cf-geo-weak/", f"{BASE}/product/probe-geo-widget/", f"{BASE}/cf-geo-elementor/", "--all", "--wp", WP)
    strong, weak = page(d, "cf-geo-strong")["summary"].get("average"), page(d, "cf-geo-weak")["summary"].get("average")
    expect("citability: strong post scores 20+ above weak", strong is not None and weak is not None and strong - weak >= 20, f"{strong} vs {weak}")
    expect("citability: weak post flagged citability-low", any(f["code"] == "citability-low" and "cf-geo-weak" in f.get("url", "") for f in d["findings"]))
    prod = page(d, "probe-geo-widget")
    kinds = {b["kind"]: b for b in prod.get("blocks", [])}
    expect("citability: product zones scored separately", {"short_description", "faq", "comparison", "specs"} <= set(kinds), sorted(kinds))
    expect("citability: short description edit path is woo_catalog", kinds.get("short_description", {}).get("edit_path") == "woo_catalog.php set short", kinds.get("short_description", {}).get("edit_path"))
    expect("citability: specs are read-only", "read-only" in kinds.get("specs", {}).get("edit_path", ""))
    el = page(d, "cf-geo-elementor")
    paths = [b.get("edit_path") for b in el.get("blocks", [])]
    expect("citability: Elementor passages map to widget paths", paths and all(str(p).startswith("/gfc0001/") for p in paths), paths)
    md = Path(OUT, "strong.md")
    src = re.search(r"\$strong = <<<'HTML'\n(.*?)\nHTML;", (ROOT / "evals/verify/geo-fixtures.php").read_text(), re.S).group(1)
    text = re.sub(r"<!--.*?-->", "", src)
    text = re.sub(r"<h2>(.*?)</h2>", r"## \1", text)
    text = re.sub(r"<li>(.*?)</li>", r"- \1\n", text)
    md.write_text("# Strong\n" + re.sub(r"<[^>]+>", "", text))
    t = py("citability.py", "--text", str(md))
    expect("citability: --text draft mode scores the same passages", t["pages"][0]["summary"].get("average") == strong, f"{t['pages'][0]['summary'].get('average')} vs {strong}")


def crawler_checks(writable):
    d = py("ai_crawlers.py", BASE, "--wp", WP, "--policy", "search", "--no-ua-probe")
    ed = d.get("editor") or {}
    expect(f"ai_crawlers: editor writable = {writable}", bool(ed.get("writable")) == writable, ed.get("suite"))
    by = {c["token"]: c for c in d.get("crawlers", [])}
    expect("ai_crawlers: all AI search bots allowed at start", all(by[t]["robots"] == "allowed" for t in ("OAI-SearchBot", "Claude-SearchBot", "PerplexityBot")))
    prop = d.get("proposal", {}).get("proposed_robots_txt", "")
    expect("ai_crawlers: search policy blocks GPTBot, keeps Sitemap", "User-agent: GPTBot\nDisallow: /" in prop and "Sitemap:" in prop)
    return prop


def robots_cycle(prop, suite):
    _, before, _ = get("/robots.txt")
    r = php("suite_settings.php", "robots", b64(prop))
    expect(f"{suite} robots dry run shows diff, not applied", not r.get("applied") and any("GPTBot" in l for l in r.get("diff", [])), len(r.get("diff", [])))
    r = php("suite_settings.php", "robots", b64(prop), "apply")
    expect(f"{suite} robots applied with rollback", r.get("applied") and r.get("rollback", "").startswith("robots b64:"))
    _, served, _ = get("/robots.txt")
    expect(f"{suite} served robots.txt blocks GPTBot", re.search(r"User-agent: GPTBot\s*\r?\nDisallow: /", served) is not None)
    d = py("ai_crawlers.py", BASE, "--no-ua-probe")
    by = {c["token"]: c for c in d.get("crawlers", [])}
    expect(f"{suite} after write: GPTBot blocked, OAI-SearchBot and Googlebot allowed",
           by["GPTBot"]["robots"] == "blocked" and by["OAI-SearchBot"]["robots"] == "allowed" and by["Googlebot"]["robots"] == "allowed")
    rb = r["rollback"].split()
    php("suite_settings.php", *rb)
    _, after, _ = get("/robots.txt")
    expect(f"{suite} rollback restores the served robots.txt", after.strip() == before.strip(), f"{len(after)} vs {len(before)} bytes")


def panel_checks():
    p = py("geo_panel.py", "init", "--brand", "Probe", "--domain", "probe.example", "--topics", "widget cleaning,widget bearings",
           "--competitor", "rival.example", "--competitor", "other.example", "--engines", "chatgpt,perplexity,google-aio", "--out", str(Path(OUT, "panel.json")))
    expect("geo_panel: init writes 10 prompts", p.get("prompts") == 10, p.get("prompts"))
    i = py("geo_panel.py", "import", str(Path(OUT, "panel.json")), str(ROOT / "evals/verify/panel-results.csv"))
    expect("geo_panel: import adds 7 rows, skips the unknown prompt", i.get("added") == 7 and len(i.get("skipped", [])) == 1)
    s = py("geo_panel.py", "score", str(Path(OUT, "panel.json")))
    sm = s.get("summary", {})
    expect("geo_panel: mention 0.5, citation 0.571, share 0.4", (sm.get("unbranded_mention_rate"), sm.get("citation_rate"), sm.get("share_of_citation")) == (0.5, 0.571, 0.4), sm)
    expect("geo_panel: brand 46.0, platform 55.6", s.get("scores") == {"brand": 46.0, "platform": 55.6}, s.get("scores"))
    expect("geo_panel: competitor gap found", any("widget bearings" in g["prompt"] for g in s.get("competitor_gaps", [])))
    return s.get("saved")


try:
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", "woocommerce", "seo-by-rank-math", "elementor", "--quiet")
    wp("theme", "activate", "hello-elementor", "--quiet")
    fx = json.loads(wp("eval-file", str(ROOT / "evals/verify/geo-fixtures.php"), "--user=admin").strip().splitlines()[0])
    log(f"fixtures: {fx}")
    combo_name = "measurement"
    log(f"== {combo_name}")
    panel_file = panel_checks()

    for combo_name, plugins, theme in COMBOS:
        wp("plugin", "deactivate", "--all", "--quiet")
        wp("plugin", "activate", "woocommerce", *plugins, "--quiet")
        wp("theme", "activate", theme, "--quiet")
        wp("rewrite", "flush")
        log(f"== {combo_name}")
        citability_checks()
        rankmath = "seo-by-rank-math" in plugins
        prop = crawler_checks(writable=rankmath)
        if rankmath:
            robots_cycle(prop, "rankmath")
        else:
            r = php("suite_settings.php", "robots", b64(prop), "apply")
            expect("yoast robots write refused with hand-over reason", "physical" in str(r.get("reason")), str(r.get("reason"))[:70])

        st, _, _ = get("/llms.txt")
        expect("llms.txt off at start", st == 404, st)
        d = py("llmstxt.py", BASE, "--wp", WP, "--generate", "--limit", "20")
        expect("llmstxt: missing reported as info", "llms-missing" in codes(d))
        draft = d.get("draft", {}).get("text", "")
        expect("llmstxt draft: H1, products, posts, no cart/checkout/account",
               draft.startswith("# Probe") and "## Products" in draft and "## Posts" in draft and not re.search(r"/(cart|checkout|my-account)/", draft))
        expect("llmstxt draft: publish advice names the suite generator", "generator" in d.get("draft", {}).get("publish", ""))
        r = php("suite_settings.php", "llms", "on", "apply")
        expect("llms on applied", r.get("applied"), r.get("serving"))
        st, body, hdr = get("/llms.txt")
        expect("llms.txt served after enabling", st == 200 and re.search(r"^# \S", body.lstrip("\ufeff"), re.M) is not None, st)
        d = py("llmstxt.py", BASE, "--wp", WP)
        gen = d.get("llms_txt", {}).get("generator", {})
        if rankmath:
            expect("rankmath llms: virtual, noindex header, preamble and noindex links flagged",
                   not gen.get("physical_files") and "llms-noindex-header" in codes(d) and "llms-preamble" in codes(d) and "llms-link-noindex" in codes(d), codes(d))
        else:
            expect("yoast llms: physical file written at the home path", LLMS_FILE.exists() and bool(gen.get("physical_files")), gen.get("physical_files"))
            expect("yoast llms: format valid (H1, links)", not ({"llms-no-h1", "llms-no-links", "llms-soft-404"} & set(codes(d))), codes(d))
        r = php("suite_settings.php", "llms", "off", "apply")
        st, _, _ = get("/llms.txt")
        expect("llms off: 404 again and no file left", st == 404 and not LLMS_FILE.exists(), st)

        a = py("geo_audit.py", BASE, "--wp", WP, "--sample", "6", "--no-ua-probe")
        cats = a.get("categories", {})
        expect("geo_audit: score over measured categories, brand/platform not measured",
               a.get("score") is not None and a.get("measured_weight") == 70 and cats["brand"]["score"] is None and cats["platform"]["score"] is None,
               f"score={a.get('score')} weight={a.get('measured_weight')}")
        expect("geo_audit: no About page flagged", "geo-no-about" in codes(a))
        m = py("geo_audit.py", BASE, "--sample", "4", "--no-ua-probe", "--measurement", str(Path(OUT, panel_file)))
        expect("geo_audit --measurement: all 100 weight measured", m.get("measured_weight") == 100 and m["categories"]["brand"]["score"] == 46, m.get("measured_weight"))

    # AIOSEO robots rules and llms dry run
    combo_name = "C: AIOSEO + Hello"
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", "woocommerce", "all-in-one-seo-pack", "--quiet")
    wp("theme", "activate", "hello-elementor", "--quiet")
    log(f"== {combo_name}")
    prop = crawler_checks(writable=True)
    robots_cycle(prop, "aioseo")
    r = php("suite_settings.php", "llms", "on")
    expect("aioseo llms dry run warns about the physical file", not r.get("applied") and "physical" in r.get("warning", ""), r.get("serving"))
finally:
    if LLMS_FILE.exists():
        log("  cleanup: llms.txt left by a suite generator on the test site; removed")
        LLMS_FILE.unlink()
    wp("plugin", "deactivate", "--all", "--quiet")
    wp("plugin", "activate", "woocommerce", "seo-by-rank-math", "elementor", "--quiet")
    wp("theme", "activate", "hello-elementor", "--quiet")
    wp("rewrite", "flush")

log()
log(f"{'ALL PASS' if not failures else str(len(failures)) + ' FAILURES'}")
for f in failures:
    log(f"  - {f}")
(ROOT / "evals/verify/results/geo-combos.txt").write_text("\n".join(lines) + "\n")
sys.exit(1 if failures else 0)
