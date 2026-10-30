"""Command line interface of the Ansys Rocky MCP server.

``ansys-rocky-mcp``            run the MCP server over stdio
``ansys-rocky-mcp setup``      register the server with every MCP client
``ansys-rocky-mcp doctor``     report the environment before the first session
"""

from __future__ import annotations

import argparse
import importlib.util
import sys

from ansys_rocky_mcp._foundation import setup_logging

__all__ = ["main"]


def _has_module(name: str) -> bool:
    """Return whether a module can be imported."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _doctor() -> int:
    """Print the state of the environment."""
    print("Ansys Rocky MCP - environment\n")
    print(f"  python            {sys.version.split()[0]} ({sys.executable})")

    optional = {
        "ansys-rocky-core": ("rocky", "drive a real Ansys Rocky application"),
        "matplotlib": ("plot", "the rocky_custom_plot tool"),
    }
    print("\n  optional dependencies")
    for module, (extra, purpose) in optional.items():
        present = _has_module(module)
        mark = "installed" if present else "missing"
        print(f"    {module:<20} {mark:<10} ({purpose})")
        if not present:
            print(f"      pip install ansys-rocky-mcp[{extra}]")

    print("\n  Ansys Rocky")
    try:
        from ansys_rocky_mcp.backends.pyrocky_backend import _detect_installations

        installations = _detect_installations()
    except Exception:
        installations = {}
    if installations:
        versions = ", ".join(str(version) for version in sorted(installations))
        print(f"    installed versions  {versions}")
    else:
        print("    no Ansys installation found")
        print(
            "      the simulator backend works without Ansys; "
            "use --backend auto for the real solver"
        )

    print("\n  MCP clients")
    from ansys_rocky_mcp.clients import verify_all

    for report in verify_all():
        mark = "registered" if report.registered else report.detail
        print(f"    {report.name:<16} {mark}")

    print("\nRun 'ansys-rocky-mcp setup' to register the server with every client.")
    return 0


def _setup(
    python: str | None = None,
    backend: str | None = None,
    remove: bool = False,
) -> int:
    """Register or unregister the server with every installed MCP client."""
    from ansys_rocky_mcp.clients import register_all, remove_all

    if remove:
        print("Removing the Ansys Rocky MCP server\n")
        reports = remove_all()
        for report in reports:
            print(f"  {report.name:<16} {report.detail}")
        print("\nRestart your AI client so it picks up the change.")
        return 0

    print("Registering the Ansys Rocky MCP server\n")
    reports = register_all(python, backend)
    for report in reports:
        mark = "registered" if report.registered else report.detail
        changed = " (updated)" if report.changed else ""
        print(f"  {report.name:<16} {mark}{changed}")
        for note in report.notes:
            print(f"      {note}")

    registered = [report for report in reports if report.registered]
    print(f"\n{len(registered)} of {len(reports)} clients have the server.")
    if not registered:
        print("No client could be registered automatically; see docs/mcp-clients.md.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface."""
    arguments = list(sys.argv[1:] if argv is None else argv)

    # Logging goes to stderr so it never interferes with the MCP protocol.
    setup_logging(level="INFO")

    if arguments and arguments[0] == "setup":
        known = _parse_known(arguments[1:])
        return _setup(known.python, known.backend, known.remove)
    if arguments and arguments[0] == "doctor":
        return _doctor()

    from ansys_rocky_mcp.server import INSTRUCTIONS, RockyMCP

    app = RockyMCP(name="Ansys Rocky", instructions=INSTRUCTIONS)
    app.run_cli(arguments)
    return 0


def _parse_known(argv: list[str]) -> argparse.Namespace:
    """Parse the flags the setup command understands."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--python", default=None, help="Interpreter that runs the server.")
    parser.add_argument(
        "--backend",
        default="mock",
        choices=["auto", "pyrocky", "mock"],
        help="Backend the registered server should use.",
    )
    parser.add_argument(
        "--remove",
        action="store_true",
        help="Remove the server from every client instead of adding it.",
    )
    known, _ = parser.parse_known_args(argv)
    return known


def run_setup(argv: list[str] | None = None) -> int:
    """Run the setup command with its flags."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    known = _parse_known(arguments[1:])
    return _setup(known.python, known.backend)


if __name__ == "__main__":
    sys.exit(main())
