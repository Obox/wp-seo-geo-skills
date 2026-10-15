#!/usr/bin/env python3
"""Mirror the canonical references/ and scripts/ trees into skills/wp-detect/.

`npx skills add` installs each skill folder on its own, so files outside a
skill folder never reach the user. Every pack skill requires wp-detect, so the
shared library ships inside it and other skills cite ../wp-detect/references/...

Usage:
  python3 scripts/sync_references.py          # copy
  python3 scripts/sync_references.py --check  # exit 1 if the mirror is stale
"""
import argparse
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "skills" / "wp-detect"
TREES = {
    ROOT / "references": TARGET / "references",
    ROOT / "scripts": TARGET / "scripts",
}
SKIP = {"__pycache__", ".DS_Store"}
SKIP_FILES = {"sync_references.py"}


def files_under(base: Path):
    out = {}
    if not base.exists():
        return out
    for p in base.rglob("*"):
        if p.is_file() and not (set(p.relative_to(base).parts) & SKIP) and p.name not in SKIP_FILES:
            out[p.relative_to(base)] = p
    return out


def diff(src: Path, dst: Path):
    a, b = files_under(src), files_under(dst)
    missing = sorted(k for k in a if k not in b)
    extra = sorted(k for k in b if k not in a)
    changed = sorted(k for k in a if k in b and not filecmp.cmp(a[k], b[k], shallow=False))
    return missing, extra, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    stale = False
    for src, dst in TREES.items():
        missing, extra, changed = diff(src, dst)
        if args.check:
            for label, items in (("missing", missing), ("extra", extra), ("changed", changed)):
                for k in items:
                    stale = True
                    print(f"{label}: {dst.relative_to(ROOT) / k}")
            continue
        if dst.exists():
            shutil.rmtree(dst)
        for rel, path in files_under(src).items():
            out = dst / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out)
        print(f"synced {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")

    if args.check:
        print("stale mirror; run scripts/sync_references.py" if stale else "mirror up to date")
        sys.exit(1 if stale else 0)


if __name__ == "__main__":
    main()
