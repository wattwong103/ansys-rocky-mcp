"""Command line entry point of the Ansys Rocky MCP server."""

from __future__ import annotations

import sys

from ansys_rocky_mcp.cli import main

__all__ = ["main"]


if __name__ == "__main__":
    sys.exit(main())
