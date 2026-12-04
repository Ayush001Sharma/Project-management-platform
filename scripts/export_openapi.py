#!/usr/bin/env python3
"""Export the backend's OpenAPI schema to docs/openapi.json (no server needed).

    python scripts/export_openapi.py            # run with the backend's dependencies installed
    python scripts/export_openapi.py --check    # exit 1 if docs/openapi.json is out of date

The schema is built from the FastAPI app object, so it always matches the code.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "openapi.json"
sys.path.insert(0, str(ROOT / "backend"))


def build_schema() -> str:
    from app.main import app  # imported here so sys.path is set first

    return json.dumps(app.openapi(), indent=2, sort_keys=False, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the committed file differs")
    args = parser.parse_args()

    schema = build_schema()
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != schema:
            print(f"{OUTPUT.relative_to(ROOT)} is out of date; run scripts/export_openapi.py", file=sys.stderr)
            return 1
        print(f"{OUTPUT.relative_to(ROOT)} is up to date")
        return 0

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(schema, encoding="utf-8", newline="\n")
    paths = json.loads(schema)["paths"]
    operations = sum(len(methods) for methods in paths.values())
    print(f"Wrote {OUTPUT.relative_to(ROOT)}: {len(paths)} paths, {operations} operations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
