"""Register the Rocky MCP server with the MCP clients on this machine.

This is a thin wrapper around :mod:`ansys_rocky_mcp.clients`; the same job is
available as ``ansys-rocky-mcp setup`` once the package is installed.

    python scripts/register_clients.py --backend mock
    python scripts/register_clients.py --verify
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ansys_rocky_mcp.clients import verify_all  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Register or verify the client configurations."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        default="mock",
        choices=["auto", "pyrocky", "mock"],
        help="Backend the registered server should use.",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Only report the state of every client.",
    )
    parser.add_argument(
        "--python",
        default=None,
        help="Interpreter that runs the server.",
    )
    options = parser.parse_args(argv)

    if options.verify:
        for report in verify_all():
            mark = "registered" if report.registered else report.detail
            print(f"  {report.name:<16} {mark}")
        return 0

    from ansys_rocky_mcp.cli import _setup

    return _setup(options.python)


if __name__ == "__main__":
    sys.exit(main())
