#!/usr/bin/env python3
"""Phase 4 acceptance: every write path goes through preflight, a dry run, and a rollback note (scripts/safe_write.py).

  python3 evals/verify/safety_test.py        # writes evals/verify/results/safety.txt

Runs on the probe site in combo A (Rank Math + WooCommerce + Elementor + Hello Elementor; fixtures from
core-fixtures.php, geo-fixtures.php, builder-fixtures.php). Checks: dry run is the default and writes nothing;
apply refuses a missing or generic confirmation; apply shows read-back and a rollback; replaying the rollback
restores the stored values byte for byte; refusals (commerce fields, Divi, non-whitelisted scripts, flags in args,
batch caps, two settings changes, two active SEO suites); stop on the first error.
Everything written is rolled back and checked.
"""
import base64
import json
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "scripts"
SITE = ROOT / "evals/sites/probe"
WP = f"wp --path={SITE}"
ENV = dict(os.environ, WP_CLI_PHP_ARGS="-d memory_limit=1024M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
OUT = Path(tempfile.mkdtemp(prefix="wsg-safety-"))
lines, failures = [], []


def log(s=""):
    print(s)
    lines.append(s)


def expect(label, ok, detail=""):
    log(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  ({detail})" if detail not in ("", None) else ""))
    if not ok:
        failures.append(label)


def wp(*args):
    out = subprocess.run(shlex.split(WP) + list(args), capture_output=True, text=True, env=ENV).stdout
    return re.split(r"PHP: \d{4}-\d\d-\d\d ", out, maxsplit=1)[0].strip()


def b64(s):
    return "b64:" + base64.b64encode(s.encode()).decode()


def sw(changes=None, *flags, rollback=None):
    args = ["python3", str(S / "safe_write.py")]
    if rollback:
        args += ["--rollback", rollback]
    else:
        f = OUT / f"plan-{len(list(OUT.iterdir()))}.json"
        f.write_text(json.dumps({"changes": changes}))
        args.append(str(f))
    p = subprocess.run(args + ["--wp", WP, "--json"] + list(flags), capture_output=True, text=True, env=ENV, cwd=OUT)
    try:
        return json.loads(p.stdout), p.returncode
    except json.JSONDecodeError:
        return {"errors": [p.stderr[-400:] or p.stdout[-400:]], "ok": False}, p.returncode


def state():
    return {"title80": wp("post", "meta", "get", "80", "rank_math_title"), "desc81": wp("post", "meta", "get", "81", "rank_math_description"),
            "desc82": wp("post", "meta", "get", "82", "rank_math_description"), "short105": wp("post", "get", "105", "--field=post_excerpt"),
            "el108": wp("post", "meta", "get", "108", "_elementor_data"), "robots": wp("option", "pluck", "rank-math-options-general", "robots_txt_content"),
            "llms": wp("eval", "echo wp_json_encode( get_option( 'rank_math_modules' ) ) . \"\\n\";")}


def changed(ref):
    now = state()
    return [k for k in ref if now[k] != ref[k]]


def has(rec, text):
    return any(text in e for e in rec.get("errors", []))


def main():
    divi = wp("post", "list", "--post_type=page", "--name=wbf-divi4", "--field=ID")
    edit108 = b64(json.dumps([{"op": "replace_text", "find": "A widget housing is the steel shell", "replace": "A widget housing is the welded steel shell"}]))
    meta = [{"script": "seo_meta.php", "args": ["set", "post", "80", "title=Safety test title %sep% %sitename%"]},
            {"script": "woo_catalog.php", "args": ["set", "short", "105", b64("Safety test short description.")]},
            {"script": "builder_content.php", "args": ["edit", "108", edit108]}]
    before = state()

    log("Preflight")
    p = subprocess.run(["python3", str(S / "preflight.py"), "--wp", WP, "--json", "--areas", "seo,content"], capture_output=True, text=True, env=ENV)
    pf = json.loads(p.stdout)
    expect("preflight block lists site, stack, backup/staging line", all(k in pf["text"] for k in ("Site:", "Stack:", "Backup/staging:")))
    expect("local probe is recognised as non-production", pf["looks_like_staging"] is True, pf["environment"])
    expect("no blockers on a single-suite stack", p.returncode == 0 and not pf["blockers"])

    log("Dry run is the default")
    rec, rc = sw(meta)
    d = changed(before)
    expect("dry run ok, three rows, nothing written", rec.get("ok") and len(rec.get("rows", [])) == 3 and not d, (rec.get("errors"), len(rec.get("rows", [])), d))
    expect("dry-run report carries PREFLIGHT and DRY RUN blocks", "PREFLIGHT" in rec.get("report", "") and "DRY RUN" in rec.get("report", ""))
    expect("caps reported across the change set", rec.get("caps") == {"posts": "2/25", "products": "1/10", "builder": "1/5"}, rec.get("caps"))

    log("Confirmation")
    for c in (None, "yes", "go ahead", "ok, proceed"):
        rec, rc = sw(meta, "--apply", *(["--confirm", c] if c else []), "--user", "admin")
        d = changed(before)
        expect(f"apply refused with confirmation {c!r}", rc == 2 and has(rec, "confirmation") and not d, (rc, rec.get("errors"), d))

    log("Apply, read-back, rollback")
    rec, rc = sw(meta, "--apply", "--confirm", "local probe site, no backup needed", "--user", "admin")
    after = state()
    expect("apply ok with read-back verified on every change", rec.get("ok") and [x["result"] for x in rec.get("applied", [])] == ["verified"] * 3, rec.get("errors"))
    expect("values changed", after["title80"].startswith("Safety test title") and after["short105"] == "Safety test short description." and "welded steel" in after["el108"])
    expect("report has ROLLBACK block and saved file", "ROLLBACK" in rec.get("report", "") and Path(rec.get("rollback_file", "/nope")).exists())
    rb = json.loads(Path(rec["rollback_file"]).read_text())
    expect("rollback file records confirmation and runs newest first", rb["confirmation"].startswith("local probe") and rb["rollback"][0]["script"] == "builder_content.php")
    rec2, rc = sw(rollback=rec["rollback_file"])
    expect("rollback replay defaults to dry run", rec2.get("ok") and rec2["mode"] == "dry-run" and not changed(after), rec2.get("errors"))
    rec2, rc = sw(None, "--apply", "--confirm", "local probe site", "--user", "admin", rollback=rec["rollback_file"])
    d = changed(before)
    expect("rollback replay restores every stored value", rec2.get("ok") and not d, (rec2.get("errors"), d))

    log("Refusals")
    rec, rc = sw([{"script": "woo_catalog.php", "args": ["set", "price", "105", b64("9.99")]}])
    expect("WooCommerce price write refused", rc == 2 and has(rec, "price, stock, SKU"))
    rec, rc = sw([{"script": "builder_content.php", "args": ["edit", divi, b64(json.dumps([{"op": "replace_text", "find": "Divi 4 body text.", "replace": "x"}]))]}],
                 "--apply", "--confirm", "local probe site")
    expect("Divi content stays dry-run only (diff shown, nothing applied)", rc == 2 and has(rec, "dry-run only") and rec.get("rows") and not rec.get("applied"))
    rec, rc = sw([{"script": "wp_object.php", "args": ["llms"]}])
    expect("non-whitelisted script refused", rc == 2 and has(rec, "not an allowed write"))
    rec, rc = sw([{"script": "seo_meta.php", "args": ["set", "post", "80", "title=x", "apply"]}])
    expect("apply inside args refused", rc == 2 and has(rec, "do not put apply"))
    rec, rc = sw([{"script": "seo_meta.php", "args": ["set", "post", "13,15,16,78,79,100,101,102,105", "description=x"]},
                  {"script": "woo_catalog.php", "args": ["set", "catdesc", "17", b64("x")]}, {"script": "woo_catalog.php", "args": ["set", "catdesc", "19", b64("x")]}])
    expect("11 products and product categories exceed the cap of 10", rc == 2 and has(rec, "exceed the cap of 10"), rec.get("caps"))
    rec, rc = sw([{"script": "suite_settings.php", "args": ["llms", "on"]}, {"script": "suite_settings.php", "args": ["robots", b64("User-agent: *\n")]}])
    expect("two settings changes in one set refused", rc == 2 and has(rec, "one per change set"))

    log("Stop on first error")
    stop = [{"script": "seo_meta.php", "args": ["set", "post", "81", "description=Stop test"]}, {"script": "builder_content.php", "args": ["edit", "108", edit108]},
            {"script": "seo_meta.php", "args": ["set", "post", "82", "description=Must not be written"]}]
    rec, rc = sw(stop, "--apply", "--confirm", "local probe site")
    mid = state()
    expect("second change fails (Elementor save without --user) and the run stops", rc == 2 and [x["result"] for x in rec.get("applied", [])] == ["verified", "failed"])
    expect("third change not written", mid["desc82"] == before["desc82"] and rec.get("not_attempted") == 1)
    expect("rollback covers the applied change only", [c["args"][2] for c in json.loads(Path(rec["rollback_file"]).read_text())["rollback"]] == ["81"])
    sw(None, "--apply", "--confirm", "local probe site", rollback=rec["rollback_file"])
    expect("restored after the stopped run", not changed(before))

    log("Settings: llms.txt and robots.txt")
    for label, ch in (("llms on", ["llms", "on"]), ("robots rule", ["robots", b64("User-agent: *\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\nDisallow: /safety-test/\n")])):
        rec, rc = sw([{"script": "suite_settings.php", "args": ch}], "--apply", "--confirm", "local probe site")
        expect(f"{label} applied and verified via suite_settings get", rec.get("ok") and rec["applied"][0]["result"] == "verified" and changed(before), rec.get("errors"))
        sw(None, "--apply", "--confirm", "local probe site", rollback=rec["rollback_file"])
        expect(f"{label} rolled back", not changed(before))

    log("Conflict: two SEO suites")
    wp("plugin", "activate", "wordpress-seo")
    rec, rc = sw(meta[:1])
    wp("plugin", "deactivate", "wordpress-seo")
    expect("preflight blocks SEO writes with two suites active", rc == 2 and any("blocked (seo)" in e for e in rec.get("errors", [])), rec.get("errors"))
    expect("state untouched", not changed(before))

    log()
    log("ALL PASS" if not failures else f"{len(failures)} FAILURES: " + "; ".join(failures))
    (ROOT / "evals/verify/results").mkdir(exist_ok=True)
    (ROOT / "evals/verify/results/safety.txt").write_text("\n".join(lines) + "\n")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
