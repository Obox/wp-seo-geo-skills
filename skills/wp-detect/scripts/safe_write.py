#!/usr/bin/env python3
"""Run an approved change set through the pack's write scripts with the full safety cycle
(references/shared/safety.md): preflight, dry run, batch caps, backup or staging confirmation, apply once with
read-back, stop on the first error, and a saved rollback that can be replayed.

  python3 safe_write.py changes.json --wp "wp --path=/srv/site"                                  # preflight + dry run
  python3 safe_write.py changes.json --wp "..." --apply --confirm "UpdraftPlus backup 2026-10-15 09:00" [--user admin]
  python3 safe_write.py --rollback .wp-seo-geo/rollback-<host>-<time>.json --wp "..."            # dry run of the rollback
  python3 safe_write.py --rollback FILE --wp "..." --apply --confirm "staging copy" [--user admin]

changes.json: {"changes": [{"script": "seo_meta.php", "args": ["set", "post", "42", "title=New title"]}, ...]}
Allowed: seo_meta.php set, builder_content.php edit|rollback, woo_catalog.php set, suite_settings.php robots|llms.
Caps per change set: 25 posts or pages, 25 terms, 10 products or product categories, 5 builder-owned items,
1 settings change (robots.txt or llms.txt). Divi, Bricks, and Flatsome content is never applied (dry run only).
Prints the report; --json prints the JSON record (also saved under .wp-seo-geo/).
"""
import argparse
import base64
import json
import re
import shlex
import subprocess
import os
import sys
import time

import preflight
import wsg

ALLOWED = {"seo_meta.php": {"set"}, "builder_content.php": {"edit", "rollback"}, "woo_catalog.php": {"set"}, "suite_settings.php": {"robots", "llms"}}
CAPS = {"posts": 25, "terms": 25, "products": 10, "builder": 5, "settings": 1}
BUILDERS = {"elementor", "bricks", "divi", "divi4", "divi5", "flatsome"}
VAGUE = re.compile(r"^\s*(y|yes|ok|okay|sure|go|go ahead|proceed|do it|approved?|confirm(ed)?|fine)\s*[.!]*\s*$", re.I)
EVIDENCE = re.compile(r"backup|back up|backed up|snapshot|restore point|staging|local|dev|test site|clone|copy", re.I)


def area(ch):
    s, cmd = ch["script"], ch["args"][0]
    return {"seo_meta.php": "seo", "builder_content.php": "content", "woo_catalog.php": "content"}.get(s) or ("robots" if cmd == "robots" else "llms")


def types_of(wp_cmd, posts, terms):
    if not posts and not terms:
        return {}, {}
    php = ("$o = array( 'p' => array(), 't' => array() );"
           f"foreach ( array( {','.join(map(str, posts)) or ''} ) as $i ) {{ $o['p'][ $i ] = get_post_type( $i ); }}"
           f"foreach ( array( {','.join(map(str, terms)) or ''} ) as $i ) {{ $t = get_term( $i ); $o['t'][ $i ] = $t && ! is_wp_error( $t ) ? $t->taxonomy : null; }}"
           "echo wp_json_encode( $o );")
    env = dict(os.environ)
    env.setdefault("WP_CLI_PHP_ARGS", "-d memory_limit=512M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
    p = subprocess.run(shlex.split(wp_cmd) + ["eval", php], capture_output=True, text=True, env=env, timeout=120)
    m = re.search(r"\{.*\}", p.stdout)
    d = json.loads(m.group(0)) if m else {"p": {}, "t": {}}
    return {int(k): v for k, v in (d.get("p") or {}).items()}, {int(k): v for k, v in (d.get("t") or {}).items()}


def targets(ch):
    """(post ids, term ids) a change touches, before type lookup."""
    s, a = ch["script"], ch["args"]
    if s == "seo_meta.php":
        ids = [int(x) for x in a[2].split(",") if x.strip().isdigit()]
        return (ids, []) if a[1] == "post" else ([], ids)
    if s == "builder_content.php":
        return [int(a[1])], []
    if s == "woo_catalog.php" and len(a) > 2 and a[2].isdigit():
        return {"short": ([int(a[2])], []), "catdesc": ([], [int(a[2])])}.get(a[1], ([], []))
    return [], []


def call(wp_cmd, ch, apply=False, user=None):
    args = list(ch["args"]) + (["apply"] if apply else []) + ([f"--user={user}"] if user and ch["script"] == "builder_content.php" else [])
    try:
        return wsg.run_php(wp_cmd, ch["script"], *args)
    except RuntimeError as e:
        return {"error": str(e)[:400]}


def rows_of(ch, r):
    """Normalized dry-run rows: target, field, before, after."""
    s = ch["script"]
    if s == "seo_meta.php" or s == "woo_catalog.php":
        return [{"target": x["target"], "field": x["field"], "before": x["before"], "after": x["after"]} for x in r.get("rows", [])]
    if s == "builder_content.php":
        if ch["args"][0] == "rollback":
            return [{"target": f"post {r.get('post')}", "field": f"restore {', '.join(r.get('restores', []))}", "before": "(current)", "after": "(saved before the write)"}]
        return [{"target": f"post {r.get('post')} ({r.get('format')})", "field": x.get("path") or x.get("op"), "before": x.get("before"), "after": x.get("after")} for x in r.get("rows", [])]
    if ch["args"][0] == "robots":
        diff = [l for l in r.get("diff", []) if l.strip() not in ("-", "+")]
        return [{"target": f"robots.txt ({r.get('suite')})", "field": r.get("store"), "before": "\n".join(l for l in diff if l.startswith("-")) or "(no removed lines)",
                 "after": "\n".join(l for l in diff if l.startswith("+")) or "(no added lines)"}]
    return [{"target": f"llms.txt ({r.get('suite')})", "field": "generator", "before": "on" if r.get("before") else "off", "after": "on" if r.get("after") else "off"}]


def to_change(cmd):
    """Normalize a rollback command string ("wp eval-file X.php args... apply") or "args... apply" to a change."""
    t = shlex.split(cmd)
    if "eval-file" in t:
        t = t[t.index("eval-file") + 1:]
        script, args = os.path.basename(t[0]), t[1:]
    else:
        script, args = "suite_settings.php", t
    args = [x for x in args if x != "apply" and not x.startswith("--user")]
    return {"script": script, "args": args}


def rollback_of(ch, r):
    s = ch["script"]
    if s == "builder_content.php" and r.get("rollback_data"):
        return [{"script": s, "args": ["rollback", str(r["rollback_data"]["post"]), "b64:" + base64.b64encode(json.dumps(r["rollback_data"]).encode()).decode()]}]
    rb = r.get("rollback")
    if not rb:
        return []
    if s == "suite_settings.php":
        return [to_change(rb)]
    return [to_change(c) for c in (rb if isinstance(rb, list) else [rb])]


def verified(wp_cmd, ch, r):
    """True, False, or a reason string. Uses the script's own read-back where it has one."""
    if r.get("error") or r.get("stopped"):
        return False
    rb = r.get("readback")
    if isinstance(rb, list):
        return all(x.get("stored") == "verified" for x in rb)
    if isinstance(rb, str):
        return rb == "verified"
    if ch["script"] == "suite_settings.php":
        st = call(wp_cmd, {"script": "suite_settings.php", "args": ["get"]})
        if ch["args"][0] == "robots":
            return (st.get("robots") or {}).get("content", "").strip() == (r.get("after") or "").strip()
        return bool((st.get("llms") or {}).get("enabled")) == bool(r.get("after"))
    if ch["script"] == "builder_content.php" and ch["args"][0] == "rollback":
        return bool(r.get("restored"))
    return "no read-back available"


def table(rows, title="DRY RUN  (nothing has been written)"):
    out = [title, "  #   target                          field                               before -> after"]
    for i, x in enumerate(rows, 1):
        b, a = str(x["before"]).replace("\n", " | "), str(x["after"]).replace("\n", " | ")
        out.append(f"  {i:<3} {x['target'][:31]:<31} {str(x['field'])[:35]:<35} {b[:70]!r} -> {a[:70]!r}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", nargs="?")
    ap.add_argument("--wp", required=True)
    ap.add_argument("--rollback", help="replay a rollback file written by an earlier apply")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--confirm", help="the user's backup or staging confirmation, verbatim")
    ap.add_argument("--user", help="WordPress admin login for Elementor saves")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if bool(a.plan) == bool(a.rollback):
        ap.error("give a change file or --rollback FILE")

    src = wsg.load_json(a.rollback or a.plan)
    changes = src.get("rollback") if a.rollback else src.get("changes")
    record = {"mode": "apply" if a.apply else "dry-run", "source": a.rollback or a.plan, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "errors": []}
    errors = record["errors"]

    if not isinstance(changes, list) or not changes:
        errors.append("no changes in the file")
    for i, ch in enumerate(changes or [], 1):
        if ch.get("script") not in ALLOWED or not ch.get("args") or ch["args"][0] not in ALLOWED[ch["script"]]:
            errors.append(f"change {i}: {ch.get('script')} {(ch.get('args') or [''])[0]} is not an allowed write")
        elif any(x == "apply" or x.startswith("--") for x in ch["args"]):
            errors.append(f"change {i}: do not put apply or flags in args; safe_write adds them")
        else:
            try:
                targets(ch)
            except (ValueError, IndexError):
                errors.append(f"change {i}: target ids must be numeric ({' '.join(ch['args'][:3])[:80]})")
    if errors:
        return finish(record, a)

    # Preflight
    pf = preflight.run(a.wp, sorted({area(ch) for ch in changes}))
    record["preflight"] = {k: v for k, v in pf.items() if k != "text"}
    for b in pf["blockers"]:
        errors.append(f"blocked ({b['area']}): {b['reason']}")

    # Dry run every change (fresh before values)
    dry, rows = [], []
    for i, ch in enumerate(changes, 1):
        r = call(a.wp, ch)
        dry.append(r)
        if r.get("error"):
            errors.append(f"change {i} ({ch['script']} {' '.join(ch['args'][:3])}): {r['error']}")
            continue
        if ch["script"] == "builder_content.php" and r.get("writable") is False:
            errors.append(f"change {i}: post {r.get('post')} is {r.get('format')} content, dry-run only in v1 ({r.get('why_not')}). Hand the diff to the user")
        rows += rows_of(ch, r)

    # Caps across the whole change set
    posts, terms = set(), set()
    for ch in changes:
        p, t = targets(ch)
        posts |= set(p)
        terms |= set(t)
    ptype, ttype = types_of(a.wp, sorted(posts), sorted(terms))
    count = {k: set() for k in CAPS}
    for ch, r in zip(changes, dry):
        p, t = targets(ch)
        for i in p:
            count["products" if ptype.get(i) in ("product", "product_variation") else "posts"].add(("p", i))
        for i in t:
            count["products" if ttype.get(i) in ("product_cat", "product_tag") else "terms"].add(("t", i))
        if ch["script"] == "builder_content.php" and r.get("format") in BUILDERS:
            count["builder"].add(("p", int(ch["args"][1])))
        if ch["script"] == "suite_settings.php":
            count["settings"].add(ch["args"][0])
    usage = {k: len(v) for k, v in count.items() if v}
    record["caps"] = {k: f"{n}/{CAPS[k]}" for k, n in usage.items()}
    settings_changes = sum(1 for ch in changes if ch["script"] == "suite_settings.php")
    for k, n in usage.items():
        if n > CAPS[k] and k != "settings":
            errors.append(f"{n} {k} targets exceed the cap of {CAPS[k]} per change set; split it")
    if settings_changes > 1:
        errors.append(f"{settings_changes} settings changes; robots.txt and llms.txt changes go one per change set")

    scope = ", ".join(f"post {i}" for i in sorted(posts)) + ("; " if posts and terms else "") + ", ".join(f"term {i}" for i in sorted(terms))
    record["rows"] = rows
    record["report"] = preflight.block(pf, scope=scope or "settings only", caps=", ".join(f"{k} {v}" for k, v in record["caps"].items()) or "n/a",
                                       fields=", ".join(sorted({str(x["field"]) for x in rows}))[:300], confirmation=a.confirm) + "\n\n" + table(rows)

    if not a.apply or errors:
        if a.apply:
            errors.append("nothing applied")
        return finish(record, a)

    # Confirmation
    if not a.confirm or VAGUE.match(a.confirm) or not EVIDENCE.search(a.confirm):
        errors.append("apply needs the user's backup or staging confirmation, verbatim (for example \"UpdraftPlus backup at 09:00\" or \"this is staging\"); "
                      "\"yes\" or \"go ahead\" is not one. Nothing applied")
        return finish(record, a)
    record["confirmation"] = a.confirm

    # Apply once, in order, stop on the first failure
    applied, rollback = [], []
    for i, ch in enumerate(changes, 1):
        r = call(a.wp, ch, apply=True, user=a.user)
        ok = verified(a.wp, ch, r)
        rollback = rollback_of(ch, r) + rollback
        applied.append({"change": i, "script": ch["script"], "args": ch["args"][:3], "result": "verified" if ok is True else ok if isinstance(ok, str) else "failed",
                        "error": r.get("error") or r.get("stopped"), "warnings": r.get("warnings") or None})
        if ok is False:
            errors.append(f"change {i} failed ({r.get('error') or r.get('stopped') or 'read-back mismatch'}); stopped. Changes after it were not applied")
            break
    record["applied"] = applied
    record["report"] = record["report"].replace("DRY RUN  (nothing has been written)", "APPLIED  (these rows were dry-run again just before the write; results below)")
    record["not_attempted"] = len(changes) - len(applied)
    if rollback:
        rb = {"site": pf["site"], "written": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "confirmation": a.confirm, "stack": pf["stack"],
              "source": a.rollback or a.plan, "rollback": rollback}
        path = stamp("rollback", pf["site"])
        path.write_text(json.dumps(rb, indent=2, ensure_ascii=False))
        record["rollback_file"] = str(path)
        record["report"] += "\n\nROLLBACK  (written " + rb["written"] + f", {len(rollback)} commands, newest change first)\n" + "\n".join(
            f"  wp eval-file {c['script']} {' '.join(shlex.quote(x) if len(x) < 120 else shlex.quote(x[:60]) + '...' for x in c['args'])} apply" for c in rollback) + \
            f"\n  Saved to {path}\n  Replay: python3 safe_write.py --rollback {path} --wp \"...\" --apply --confirm \"...\""
    return finish(record, a)


def stamp(prefix, site):
    wsg.OUT_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{prefix}-{wsg.host_slug(site)}-{time.strftime('%Y%m%d-%H%M%S')}"
    path, n = wsg.OUT_DIR / f"{base}.json", 1
    while path.exists():
        n += 1
        path = wsg.OUT_DIR / f"{base}-{n}.json"
    return path.resolve()


def finish(record, a):
    record["ok"] = not record["errors"]
    path = stamp("write" if record["mode"] == "apply" else "dryrun", record.get("preflight", {}).get("site") or "https://site")
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False))
    record["saved"] = str(path)
    if a.json:
        print(json.dumps(record, indent=2, ensure_ascii=False))
    else:
        print(record.get("report", ""))
        for x in record.get("applied", []):
            print(f"  applied change {x['change']}: {x['result']}" + (f" ({x['error']})" if x.get("error") else ""))
        for e in record["errors"]:
            print(f"ERROR: {e}")
        print(f"\n{'OK' if record['ok'] else 'NOT OK'}  ({record['mode']}; record saved to {path})")
    sys.exit(0 if record["ok"] else 2)


if __name__ == "__main__":
    main()
