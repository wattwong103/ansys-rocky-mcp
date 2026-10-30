"""Audit every Rocky API method the server calls against the upstream stubs.

The mock backend can hide a call that does not exist in the real Rocky API.
This script cross-checks the method names used in ``src/`` against the
``src/ansys/rocky/app/*.pyi`` type stubs published in the ``ansys/pyrocky``
repository, and reports any that cannot be found.
"""

from __future__ import annotations

import argparse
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
INDEX = ROOT / "data" / "rocky_api_methods.json"

# Methods that exist at runtime but are not declared in the stubs. They come
# from base classes the stubs only reference (kraken20 ``KAGrid``, sci20
# ``ITimeStep``) or from the Rocky script engine's application object. The
# official Rocky scripts in ansys/rocky-modules-scripts call every one of
# them, so they are part of the real API surface.
INHERITED = {
    # kraken20 KAGrid: grid function arrays and per-particle counts.
    "GetArray",
    "GetNumberOfNodes",
    # sci20 time step interface: the time set values.
    "GetValues",
    # kraken20 KAGrid curve accessors used by the Rocky post-processing scripts.
    "GetCurve",
    "GetNumpyCurve",
    "GetMax",
    "GetMin",
    "GetAverage",
    "GetUserProcess",
    # kraken20 KAGrid grid function interface.
    "GetLocation",
    "GetNumberOfElements",
    # Geometry base class: the official Rocky boundary and mixing scripts
    # read the node count, the grid function presence and the bounding box
    # of a geometry.
    "HasGridFunction",
    "GetBoundingBox",
}

CALL = re.compile(
    r"\.(Get|Set|Create|Import|Start|Stop|Is|Has|Add|Remove|Enable|Disable|Reset|Refresh|"
    r"Delete|Update|Open|Save|Close|Exit|Extend|Apply|Iter|Playback|Export)[A-Za-z0-9_]*\s*\("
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


def called_methods() -> set[str]:
    """Return every Rocky-style method call made by the real-API-facing code."""
    used: set[str] = set()
    for path in real_api_files():
        for match in CALL.finditer(path.read_text(encoding="utf-8")):
            used.add(match.group(0).lstrip(".").rstrip("( \t").strip())
    return used


CLASS_RE = re.compile(r"^class (\w+)\s*(?:\(([^)]*)\))?\s*:", re.M)
DEF_RE = re.compile(r"^    def (\w+)\s*\(", re.M)


def parse_class_methods(sources: dict[str, str]) -> dict[str, set[str]]:
    """Return the method names defined by each class in the upstream stubs.

    Methods inherited from a base class are included, so a subclass reports
    the full surface a caller can rely on.
    """
    own: dict[str, set[str]] = {}
    bases: dict[str, list[str]] = {}

    for text in sources.values():
        matches = list(CLASS_RE.finditer(text))
        for index, match in enumerate(matches):
            name = match.group(1)
            raw_bases = match.group(2) or ""
            base_names = [base.strip().split("[")[0] for base in raw_bases.split(",")]
            base_names = [base for base in base_names if base and base != "object"]
            bases.setdefault(name, []).extend(base_names)

            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            body = text[match.end() : end]
            own.setdefault(name, set()).update(DEF_RE.findall(body))

    resolved: dict[str, set[str]] = {}

    def resolve(name: str, seen: frozenset[str] = frozenset()) -> set[str]:
        if name in resolved:
            return resolved[name]
        if name in seen:
            return set()
        methods = set(own.get(name, set()))
        for base in bases.get(name, []):
            methods |= resolve(base, seen | {name})
        resolved[name] = methods
        return methods

    return {name: resolve(name) for name in own}


def write_index(defined: set[str], class_methods: dict[str, set[str]]) -> None:
    """Write the upstream method names to the committed index file."""
    payload = {
        "source": "ansys/pyrocky :: src/ansys/rocky/app/*.pyi",
        "note": "Generated by scripts/audit_api_calls.py --write-index",
        "method_count": len(defined),
        "inherited": sorted(INHERITED),
        "methods": sorted(defined),
        "classes": {name: sorted(methods) for name, methods in sorted(class_methods.items())},
    }
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {INDEX} ({len(defined)} method names, {len(class_methods)} classes)")


def main() -> int:
    """Audit the real-API-facing calls against the upstream stubs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write-index",
        action="store_true",
        help="Write the upstream method names to data/rocky_api_methods.json.",
    )
    options = parser.parse_args()

    stubs = fetch_stubs()
    corpus = "\n".join(stubs.values())
    defined = set(re.findall(r"def (\w+)\s*\(", corpus))
    class_methods = parse_class_methods(stubs)

    if options.write_index:
        write_index(defined, class_methods)

    used = called_methods()
    unresolved = sorted(name for name in used if name not in defined and name not in INHERITED)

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
