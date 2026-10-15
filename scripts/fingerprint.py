#!/usr/bin/env python3
"""Run wp-detect and save the fingerprint. Read-only.

  python3 fingerprint.py --wp "wp --path=/srv/www/site"         # WP-CLI (preferred)
  python3 fingerprint.py --wp "wp --ssh=deploy@host/srv/site"   # WP-CLI over SSH
  python3 fingerprint.py --url https://example.com              # URL only (or REST with WP_USER/WP_APP_PASSWORD)
  python3 fingerprint.py --show .wp-seo-geo/fingerprint-example.com.json

Saves .wp-seo-geo/fingerprint-<host>.json and prints the stack line and conflicts.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
BEGIN = "-----BEGIN WP-SEO-GEO FINGERPRINT-----"
END = "-----END WP-SEO-GEO FINGERPRINT-----"


def extract(output):
    if BEGIN not in output or END not in output:
        raise ValueError("fingerprint markers not found in WP-CLI output")
    return json.loads(output.split(BEGIN, 1)[1].split(END, 1)[0])


def run_wp(wp_cmd, no_http=False):
    cmd = shlex.split(wp_cmd) + ["eval-file", "-"] + (["no-http"] if no_http else [])
    env = dict(os.environ)
    env.setdefault("WP_CLI_PHP_ARGS", "-d error_reporting=E_ALL&~E_DEPRECATED&~E_NOTICE")
    php = (HERE / "detect.php").read_text()
    p = subprocess.run(cmd, input=php, capture_output=True, text=True, env=env)
    try:
        return extract(p.stdout + "\n" + p.stderr)
    except ValueError:
        sys.stderr.write(p.stderr[-2000:])
        raise


def stack_line(fp):
    seo = fp.get("seo") or {}
    parts = []
    if seo.get("adapter") in (None, "none"):
        parts.append("no SEO suite")
    else:
        s = f"{seo.get('name') or seo.get('adapter')} {seo.get('version') or ''}".strip()
        if seo.get("pro"):
            s += " + " + ", ".join(p["plugin"].split("/")[0] for p in seo["pro"])
        if seo.get("state") == "not-configured":
            s += " (not configured)"
        parts.append(s)
    woo = fp.get("woocommerce") or {}
    if woo.get("active"):
        parts.append(f"WooCommerce {woo.get('version') or ''}".strip())
    b = fp.get("builders") or {}
    for name in b.get("active") or []:
        parts.append(f"{name} {(b.get('versions') or {}).get(name) or ''}".strip())
    t = fp.get("theme") or {}
    if t.get("name") or t.get("template"):
        s = f"{t.get('name') or t.get('template')} {t.get('version') or ''}".strip()
        if t.get("child"):
            s += f" (child: {t.get('stylesheet')})"
        parts.append(s)
    parts.append(f"access: {fp.get('source')}")
    return " · ".join(parts)


def report(fp):
    print(stack_line(fp))
    for c in fp.get("conflicts") or []:
        print(f"  [{c['severity']}] {c['code']}: {c['detail']}")
    w = fp.get("writes") or {}
    blocked = [k for k, v in w.items() if not v]
    if fp.get("source") == "url":
        print("  read-only (URL access)")
    elif blocked:
        print("  writes blocked: " + ", ".join(blocked))
    if fp.get("unknown"):
        print("  not determined: " + ", ".join(fp["unknown"]))


def save(fp, out_dir):
    host = urllib.parse.urlparse(fp["site"]["home"]).netloc.replace(":", "_") or "site"
    out = Path(out_dir) / f"fingerprint-{host}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fp, indent=2, ensure_ascii=False))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--wp", help='WP-CLI command prefix, e.g. "wp --path=/srv/site"')
    g.add_argument("--url", help="site URL for URL-only or REST detection")
    g.add_argument("--show", help="print the stack line for a saved fingerprint")
    ap.add_argument("--no-http", action="store_true", help="WP-CLI mode: skip loopback HTTP checks")
    ap.add_argument("--out", default=".wp-seo-geo", help="output directory (default .wp-seo-geo)")
    args = ap.parse_args()

    if args.show:
        report(json.loads(Path(args.show).read_text()))
        return
    if args.wp:
        fp = run_wp(args.wp, args.no_http)
    else:
        sys.path.insert(0, str(HERE))
        import detect_url
        fp = detect_url.detect(args.url)
    path = save(fp, args.out)
    report(fp)
    print(f"  saved: {path}")


if __name__ == "__main__":
    main()
