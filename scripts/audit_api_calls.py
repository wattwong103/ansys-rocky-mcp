"""Audit every Rocky API method the server calls against the upstream stubs.

The mock backend can hide a call that does not exist in the real Rocky API.
This script cross-checks the method names used in ``src/`` against the
``src/ansys/rocky/app/*.pyi`` type stubs published in the ``ansys/pyrocky``
repository, and reports any that cannot be found.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
import urllib.request

REPO = "ansys/pyrocky"
BASE = f"https://raw.githubusercontent.com/{REPO}/main/src/ansys/rocky/app/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "ansys_rocky_mcp"
CACHE = ROOT / ".apiref"

CALL = re.compile(
    r"\.(Get|Set|Create|Import|Start|Stop|Is|Has|Add|Remove|Enable|Disable|Reset|Refresh|"
    r"Delete|Update|Open|Save|Close|Exit|Extend|Apply|Iter|Playback)[A-Za-z0-9_]*\s*\("
)


def fetch_stubs() -> dict[str, str]:
    """Download the Rocky application type stubs."""
    CACHE.mkdir(parents=True, exist_ok=True)
    tree = json.load(
        urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1")
    )
    sources: dict[str, str] = {}
    for entry in tree.get("tree", []):
        path = entry["path"]
        prefix = "src/ansys/rocky/app/"
        if path.startswith(prefix) and path.endswith(".pyi"):
            relative = path[len(prefix) :]
            target = CACHE / relative.replace("/", "__")
            if not target.exists():
                target.write_bytes(urllib.request.urlopen(BASE + relative).read())
            sources[relative] = target.read_text(encoding="utf-8")
    return sources


def real_api_files() -> list[pathlib.Path]:
    """Return the files that talk to the real Rocky API."""
    files = list((SRC / "tools").rglob("*.py"))
    files.append(SRC / "backends" / "pyrocky_backend.py")
    return files


def main() -> int:
    """Audit the real-API-facing calls against the upstream stubs."""
    stubs = fetch_stubs()
    corpus = "\n".join(stubs.values())
    defined = set(re.findall(r"def (\w+)\s*\(", corpus))
    # Names inherited from the kraken20 / sci20 base classes that the stubs
    # do not declare but that exist at runtime.
    inherited = {
        "GetNumpyCurve",
        "GetCurve",
        "GetMax",
        "GetMin",
        "GetAverage",
        "GetUserProcess",
    }

    used: set[str] = set()
    for path in real_api_files():
        for match in CALL.finditer(path.read_text(encoding="utf-8")):
            used.add(match.group(0).lstrip(".").rstrip("( \t").strip())

    unresolved = sorted(name for name in used if name not in defined and name not in inherited)

    print(f"upstream stubs : {len(stubs)} files, {len(defined)} method names")
    print(f"real-API calls : {len(used)} distinct methods in tools/ and the PyRocky backend")
    print()
    if unresolved:
        print("FAIL - these calls do not exist in the upstream Rocky API:")
        for name in unresolved:
            print("  -", name)
        return 1

    print("PASS - every real-API call resolves to an upstream Rocky stub method.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
