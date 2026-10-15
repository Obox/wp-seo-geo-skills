#!/usr/bin/env python3
"""Write preflight: the PREFLIGHT block from references/shared/safety.md, filled from the live site. Read-only.

  python3 preflight.py --wp "wp --path=/srv/site"                    # stack, environment, conflicts, backup tools
  python3 preflight.py --wp "..." --areas seo,content,robots          # + blockers for those write areas

Areas: seo (suite meta), schema, content (builder text, WooCommerce descriptions), robots (robots.txt editor),
llms (llms.txt generator). A blocker means no write in that area until it is resolved. The backup or staging
confirmation itself always comes from the user; tools found here are context, not proof of a usable backup.
Used by safe_write.py before every dry run and apply.
"""
import argparse
import json
import re
import shlex
import subprocess
import os
import urllib.parse

import fingerprint

BACKUP_PLUGINS = {
    "updraftplus": "UpdraftPlus", "backwpup": "BackWPup", "blogvault-real-time-backup": "BlogVault", "jetpack": "Jetpack (VaultPress Backup if enabled)",
    "jetpack-backup": "Jetpack VaultPress Backup", "all-in-one-wp-migration": "All-in-One WP Migration", "duplicator": "Duplicator", "duplicator-pro": "Duplicator Pro",
    "wpvivid-backuprestore": "WPvivid", "backup-backup": "Backup Migration", "backupbuddy": "Solid Backups", "solid-backups": "Solid Backups",
    "wp-time-capsule": "WP Time Capsule", "xcloner-backup-and-restore": "XCloner", "boldgrid-backup": "Total Upkeep", "wp-database-backup": "WP Database Backup",
}
STAGING_HOST = re.compile(r"(^|[.-])(staging|stage|stg|dev|develop|test|qa|uat|preview)([.-]|$)|\.(local|test|localhost|invalid)$|^localhost$|^127\.|"
                          r"\.wpengine\.com$|\.kinsta\.cloud$|\.flywheelstaging\.com$|\.wpstagecoach\.com$|\.instawp\.xyz$|\.tastewp\.com$", re.I)
AREA_FLAG = {"seo": "seo", "schema": "schema", "content": "content", "robots": "robots", "llms": "seo"}


def last_backup(wp_cmd):
    php = ("$u = get_option( 'updraft_last_backup' ); $b = get_option( 'backwpup_cfg_lastrun', null );"
           "echo wp_json_encode( array( 'updraftplus' => is_array( $u ) && ! empty( $u['backup_time'] ) ? gmdate( 'c', (int) $u['backup_time'] ) : null ) );")
    env = dict(os.environ)
    env.setdefault("WP_CLI_PHP_ARGS", "-d memory_limit=512M -d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
    p = subprocess.run(shlex.split(wp_cmd) + ["eval", php], capture_output=True, text=True, env=env, timeout=120)
    m = re.search(r"\{.*\}", p.stdout)
    return json.loads(m.group(0)) if m else {}


def run(wp_cmd, areas=()):
    fp = fingerprint.run_wp(wp_cmd, no_http=True)
    site = fp.get("site", {})
    host = urllib.parse.urlparse(site.get("home", "")).hostname or ""
    env_type = site.get("environment") or "production"
    active = [p.split("/")[0] for p in (fp.get("other") or {}).get("active_plugins", [])]
    tools = [BACKUP_PLUGINS[s] for s in active if s in BACKUP_PLUGINS]
    try:
        backups = last_backup(wp_cmd) if tools else {}
    except Exception:
        backups = {}
    looks_staging = env_type in ("local", "development", "staging") or bool(STAGING_HOST.search(host))
    writes = fp.get("writes") or {}
    blockers = []
    for a in areas:
        flag = AREA_FLAG.get(a, a)
        if writes.get(flag) is False:
            why = [c["detail"] for c in fp.get("conflicts", []) if any(b.startswith(flag) for b in c.get("blocks", []))]
            blockers.append({"area": a, "reason": "; ".join(why) or f"{flag} writes are blocked by the fingerprint"})
    if any(a in ("seo", "schema", "robots", "llms") for a in areas) and (fp.get("seo") or {}).get("adapter") in (None, "generic", "none"):
        blockers.append({"area": "seo", "reason": "No first-class SEO suite: suite writes are not possible (references/plugins/generic.md)"})
    out = {
        "site": site.get("home"), "environment": env_type, "looks_like_staging": looks_staging, "stack": fingerprint.stack_line(fp),
        "conflicts": [{"code": c["code"], "severity": c["severity"], "blocks": c.get("blocks", [])} for c in fp.get("conflicts", [])],
        "writes": writes, "backup_tools": tools, "last_backup": {k: v for k, v in backups.items() if v}, "blockers": blockers,
        "blog_public": site.get("blog_public"), "multisite": site.get("multisite"),
    }
    out["text"] = block(out)
    return out


def block(p, scope=None, caps=None, fields=None, confirmation=None):
    lines = ["PREFLIGHT",
             f"  Site:            {p['site']}  (environment: {p['environment']}{', looks like staging' if p['looks_like_staging'] else ''})",
             f"  Stack:           {p['stack']}",
             f"  Conflicts:       {', '.join(c['code'] + ' [' + c['severity'] + ']' for c in p['conflicts']) or 'none'}",
             f"  Backup/staging:  {confirmation or 'NOT CONFIRMED (ask the user; state the backup time and tool, or that this is staging/local)'}",
             f"  Backup tools:    {', '.join(p['backup_tools']) or 'none detected (host backups are not visible from WordPress)'}"
             + (f"; last UpdraftPlus backup {p['last_backup']['updraftplus']}" if p["last_backup"].get("updraftplus") else ""),
             "  Access level:    wp-cli"]
    if scope is not None:
        lines.append(f"  Scope:           {scope}")
    if caps is not None:
        lines.append(f"  Batch caps:      {caps}")
    if fields is not None:
        lines.append(f"  Fields:          {fields}")
    for b in p["blockers"]:
        lines.append(f"  BLOCKED ({b['area']}): {b['reason']}")
    if not p["looks_like_staging"]:
        lines.append("  Note:            production site. Prefer running the change on staging first, then repeat it here.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wp", required=True)
    ap.add_argument("--areas", default="", help="comma-separated: seo, schema, content, robots, llms")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    p = run(a.wp, [x.strip() for x in a.areas.split(",") if x.strip()])
    print(json.dumps(p, indent=2, ensure_ascii=False) if a.json else p["text"])
    raise SystemExit(2 if p["blockers"] else 0)


if __name__ == "__main__":
    main()
