"""Vendored Common MCP foundation.

These modules are copied from ``ansys-common-mcp`` (Apache-2.0,
Copyright Synopsys and ANSYS) so that the Rocky MCP server can be
installed on its own, without another Ansys distribution. See the
``LICENSE`` file in this directory.
"""

from ansys_rocky_mcp._foundation.context import PyAnsysBaseAppContext
from ansys_rocky_mcp._foundation.helpers import PersistentPythonSession
from ansys_rocky_mcp._foundation.logging_config import get_logger, setup_logging
from ansys_rocky_mcp._foundation.server import PyAnsysBaseMCP
from ansys_rocky_mcp._foundation.tools import create_custom_plot, execute_python_code

__all__ = [
    "PersistentPythonSession",
    "PyAnsysBaseAppContext",
    "PyAnsysBaseMCP",
    "create_custom_plot",
    "execute_python_code",
    "get_logger",
    "setup_logging",
]
