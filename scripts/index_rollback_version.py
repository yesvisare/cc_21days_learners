#!/usr/bin/env python
"""
Roll back DEFAULT_VERSION in .env to a previous value.

Usage:
  python scripts/index_rollback_version.py --version 1.0
  # Optional:
  #   --env-path .env
  #   --no-backup
"""
import argparse
import datetime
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
    ap.add_argument("--version", required=True, help="semantic version to roll back to, e.g. 1.0")
    ap.add_argument("--env-path", default=".env", help="path to .env (default: .env)")
    ap.add_argument("--no-backup", action="store_true", help="skip .env backup")
    args = ap.parse_args()

    if not SEMVER.match(args.version):
        print("[ERR] Version must be digits with dots, like 1.0 or 1.2.3", file=sys.stderr)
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
    print(f"[OK] Rolled back DEFAULT_VERSION: {prev or '(none)'} → {args.version} in {env_path}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
