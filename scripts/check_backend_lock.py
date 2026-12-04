#!/usr/bin/env python3
"""Check that the installed backend environment matches backend/constraints.txt exactly.

    python scripts/check_backend_lock.py           # exit 1 on any difference
    python scripts/check_backend_lock.py --write   # rewrite the lock from this environment

Run it with the backend's Python (the venv you installed requirements into). CI runs it
after `pip install -r requirements.txt -c constraints.txt`, so every installed package
is known to be pinned: an unpinned or drifted package (like the transitive
opentelemetry-api release that once broke every request) fails the build with a clear
message instead of an obscure 500. Standard library only.
"""

import argparse
import re
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "backend" / "constraints.txt"
IGNORED = {"pip", "setuptools", "wheel"}


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def installed() -> dict[str, str]:
    found = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if name and normalise(name) not in IGNORED:
            found[normalise(name)] = dist.version
    return found


def locked() -> tuple[list[str], dict[str, str]]:
    header, pins = [], {}
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            if not pins:
                header.append(line)
            continue
        name, _, version = stripped.partition("==")
        pins[normalise(name)] = version.strip()
    return header, pins


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="rewrite constraints.txt from this environment")
    args = parser.parse_args()

    current = installed()
    header, pins = locked()
    if args.write:
        lines = header + [f"{name}=={version}" for name, version in sorted(current.items())]
        LOCK.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {LOCK.relative_to(ROOT)} with {len(current)} packages")
        return 0

    problems = []
    for name, version in sorted(current.items()):
        if name not in pins:
            problems.append(f"installed but not locked: {name}=={version}")
        elif pins[name] != version:
            problems.append(f"version drift: {name} installed {version}, locked {pins[name]}")
    for name in sorted(set(pins) - set(current)):
        problems.append(f"locked but not installed: {name}=={pins[name]}")

    if problems:
        print(f"{LOCK.relative_to(ROOT)} does not match the installed environment:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        print("Install with `pip install -r requirements.txt -c constraints.txt`, or regenerate the "
              "lock deliberately (see the header of constraints.txt).", file=sys.stderr)
        return 1
    print(f"{LOCK.relative_to(ROOT)}: all {len(current)} installed packages match the lock")
    return 0


if __name__ == "__main__":
    sys.exit(main())
