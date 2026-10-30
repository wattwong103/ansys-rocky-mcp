"""Check that the source distribution carries the documentation."""

from __future__ import annotations

import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WANTED = [
    "docs/tool-reference.md",
    "docs/getting-started.md",
    "docs/user-guide.md",
    "docs/README.md",
    "AGENTS.md",
    "CHANGELOG.md",
    "NOTICE",
    "data/rocky_api_methods.json",
    "src/ansys_rocky_mcp/_foundation/LICENSE",
]


def main() -> None:
    """Print whether each file is in the sdist."""
    archives = sorted((ROOT / "dist").glob("ansys_rocky_mcp-*.tar.gz"))
    if not archives:
        print("no sdist found")
        return
    with tarfile.open(archives[-1]) as archive:
        names = archive.getnames()
    print(f"{archives[-1].name}: {len(names)} entries")
    missing = []
    for want in WANTED:
        hit = next((name for name in names if name.endswith(want)), None)
        print(f"  {want:<45} {hit or 'MISSING'}")
        if hit is None:
            missing.append(want)
    if missing:
        raise SystemExit(f"missing from the sdist: {missing}")


if __name__ == "__main__":
    main()
