"""Command line entry point of the Ansys Rocky MCP server."""

from __future__ import annotations

import sys

from ansys.common.mcp.logging_config import setup_logging

from ansys_rocky_mcp.server import INSTRUCTIONS, RockyMCP

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    """Run the Rocky MCP server from the command line."""
    # Logging goes to stderr so it never interferes with the MCP protocol.
    setup_logging(level="INFO")
    app = RockyMCP(name="Ansys Rocky", instructions=INSTRUCTIONS)
    app.run_cli(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
