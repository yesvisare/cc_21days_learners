#!/usr/bin/env python
"""
Promote a version by updating DEFAULT_VERSION (and optional ALLOW_VERSION_FALLBACK) in your .env.

Usage:
  python scripts/index_promote_version.py --version 1.1
  # Optional:
  #   --env-path .env
  #   --allow-fallback 1          (set ALLOW_VERSION_FALLBACK=1)
  #   --no-backup                 (skip .env backup)
"""
import argparse
import datetime
import os
import re
import sys
from pathlib import Path

SEMVER = re.compile(r"^\d+(\.\d+){0,2}$")

def set_env_key(env_path: Path, key: str, value: str) -> None:
    text = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    if re.search(rf"^{re.escape(key)}=.*$", text, flags=re.M):
        text = re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
    else:
        if text and not text.endswith("\n"):
            text += "\n"
        text += f"{key}={value}\n"
    env_path.write_text(text, encoding="utf-8")

def backup(env_path: Path) -> Path:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = env_path.with_suffix(env_path.suffix + f".bak.{ts}")
    if env_path.exists():
        bak.write_text(env_path.read_text(encoding="utf-8"), encoding="utf-8")
    return bak

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, help="semantic version, e.g. 1.1 or 2.0.3")
    ap.add_argument("--env-path", default=".env", help="path to .env (default: .env)")
    ap.add_argument("--allow-fallback", choices=["0", "1"], help="set ALLOW_VERSION_FALLBACK")
    ap.add_argument("--no-backup", action="store_true", help="skip .env backup")
    args = ap.parse_args()

    if not SEMVER.match(args.version):
        print("[ERR] Version must be digits with dots, like 1.1 or 2.0.3", file=sys.stderr)
        return 2

    env_path = Path(args.env_path)
    if not args.no_backup:
        bak = backup(env_path)
        print(f"[i] Backup written: {bak}")

    prev = None
    if env_path.exists():
        m = re.search(r"^DEFAULT_VERSION=(.*)$", env_path.read_text(encoding="utf-8"), flags=re.M)
        prev = m.group(1).strip() if m else None

    set_env_key(env_path, "DEFAULT_VERSION", args.version)
    if args.allow_fallback is not None:
        set_env_key(env_path, "ALLOW_VERSION_FALLBACK", args.allow_fallback)

    print(f"[OK] DEFAULT_VERSION: {prev or '(none)'} → {args.version} in {env_path}")
    if args.allow_fallback is not None:
        print(f"[OK] ALLOW_VERSION_FALLBACK set to {args.allow_fallback}")
    print("Ensure your app reads DEFAULT_VERSION & ALLOW_VERSION_FALLBACK at runtime.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
