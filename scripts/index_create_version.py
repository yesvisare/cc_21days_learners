#!/usr/bin/env python
"""
Create a new logical version namespace for Pinecone.

Usage:
  python scripts/index_create_version.py --version 1.1
  # Optional:
  #   --base-namespace kickstart
  #   --print-export     (prints shell commands to set env for next run)

Examples it will print:
  PowerShell:
    $env:PINECONE_NAMESPACE="kickstart_v1.1"; python scripts/ingest.py
  bash/zsh:
    PINECONE_NAMESPACE="kickstart_v1.1" python scripts/ingest.py
"""
import os
import re
import argparse
import sys

SEMVER = re.compile(r"^\d+(\.\d+){0,2}$")

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, help="semantic version, e.g. 1.1 or 2.0.3")
    ap.add_argument("--base-namespace", default=os.getenv("PINECONE_NAMESPACE", "kickstart"),
                    help="base namespace (default: env PINECONE_NAMESPACE or 'kickstart')")
    ap.add_argument("--print-export", action="store_true", help="print shell export commands")
    args = ap.parse_args()

    if not SEMVER.match(args.version):
        print("[ERR] Version must be digits with dots, like 1.1 or 2.0.3", file=sys.stderr)
        return 2

    target_ns = f"{args.base_namespace}_v{args.version}"
    # Pinecone namespace constraints are pretty permissive; keep it alnum + _ + - + .
    if not re.match(r"^[A-Za-z0-9._-]+$", target_ns):
        print(f"[ERR] Illegal characters in namespace: {target_ns}", file=sys.stderr)
        return 2

    print(f"[OK] Create version namespace: {target_ns}")
    print("Next: run your ingestion targeting that namespace.")
    if args.print_export:
        print("\n# PowerShell")
        print(f'$env:PINECONE_NAMESPACE="{target_ns}"; python scripts/ingest.py')
        print("# bash/zsh")
        print(f'PINECONE_NAMESPACE="{target_ns}" python scripts/ingest.py')
    return 0

if __name__ == "__main__":
    sys.exit(main())
