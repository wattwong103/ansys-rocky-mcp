"""Register the Ansys Rocky MCP server with the MCP clients on this machine.

Idempotent: running it twice leaves the same configuration. Every file is
backed up before it is modified.

    python scripts/register_clients.py                 # use the project venv
    python scripts/register_clients.py --backend auto  # drive a real Rocky

Note for Claude Desktop: the running application rewrites
``claude_desktop_config.json`` when it exits, which drops any entry added
while it is open. Close Claude Desktop first, then run this script.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"

CLAUDE_DESKTOP = Path(os.path.expandvars(r"%APPDATA%\Claude\claude_desktop_config.json"))
CODEX_CONFIG = Path(os.path.expandvars(r"%USERPROFILE%\.codex\config.toml"))
CLAUDE_CODE_CONFIG = Path(os.path.expandvars(r"%USERPROFILE%\.claude.json"))

CODEX_SECTION = "mcp_servers.ansys-rocky"


def _toml_string(value: str) -> str:
    """Escape a value for a TOML basic string.

    Windows paths contain backslashes, which TOML basic strings treat as
    escape characters, so they must be doubled.
    """
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _python_command(python: Path) -> tuple[str, list[str]]:
    """Return the command and arguments that start the MCP server."""
    return str(python), ["-m", "ansys_rocky_mcp"]


def register_claude_desktop(python: Path, backend: str) -> bool:
    """Add the server to the Claude Desktop configuration."""
    if not CLAUDE_DESKTOP.exists():
        print(f"SKIP Claude Desktop: {CLAUDE_DESKTOP} not found")
        return False

    shutil.copy2(CLAUDE_DESKTOP, CLAUDE_DESKTOP.with_suffix(".json.bak"))
    data = json.loads(CLAUDE_DESKTOP.read_text(encoding="utf-8"))
    command, args = _python_command(python)
    data.setdefault("mcpServers", {})["ansys-rocky"] = {
        "command": command,
        "args": [*args, "--backend", backend],
    }
    CLAUDE_DESKTOP.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"OK   Claude Desktop  {CLAUDE_DESKTOP}")
    return True


def register_codex(python: Path, backend: str) -> bool:
    """Add the server to the Codex CLI configuration."""
    if not CODEX_CONFIG.exists():
        print(f"SKIP Codex: {CODEX_CONFIG} not found")
        return False

    text = CODEX_CONFIG.read_text(encoding="utf-8")
    command, args = _python_command(python)
    arg_list = ", ".join(_toml_string(arg) for arg in [*args, "--backend", backend])
    block = (
        f"\n[{CODEX_SECTION}]\n"
        f"command = {_toml_string(command)}\n"
        f"args = [{arg_list}]\n"
        "startup_timeout_sec = 90\n"
        "tool_timeout_sec = 600\n"
    )

    lines = text.splitlines(keepends=True)
    kept: list[str] = []
    skipping = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("["):
            skipping = stripped == f"[{CODEX_SECTION}]"
        if not skipping:
            kept.append(line)
    body = "".join(kept).rstrip("\n") + "\n"

    shutil.copy2(CODEX_CONFIG, CODEX_CONFIG.with_suffix(".toml.bak"))
    CODEX_CONFIG.write_text(body + block, encoding="utf-8")
    print(f"OK   Codex CLI       {CODEX_CONFIG}")
    return True


def register_claude_code(python: Path, backend: str) -> bool:
    """Add the server to the Claude Code user configuration."""
    command, args = _python_command(python)
    exe = None
    for candidate in (
        Path(
            os.path.expandvars(
                r"%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe"
            )
        ),
        Path("/usr/local/bin/claude"),
        Path("/usr/bin/claude"),
    ):
        if candidate.exists():
            exe = candidate
            break
    if exe is None:
        print("SKIP Claude Code: the 'claude' executable was not found")
        return False

    # Make the registration idempotent: drop any previous entry first.
    subprocess.run(
        [str(exe), "mcp", "remove", "ansys-rocky", "--scope", "user"],
        capture_output=True,
        text=True,
        check=False,
    )

    result = subprocess.run(
        [
            str(exe),
            "mcp",
            "add",
            "--scope",
            "user",
            "ansys-rocky",
            "--",
            command,
            *args,
            "--backend",
            backend,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        print(f"FAIL Claude Code: {result.stderr.strip() or result.stdout.strip()}")
        return False
    print(f"OK   Claude Code    {CLAUDE_CODE_CONFIG}")
    return True


def main() -> int:
    """Register the server with every MCP client found on this machine."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        default="mock",
        choices=["auto", "pyrocky", "mock"],
        help="Backend the server should use.",
    )
    parser.add_argument(
        "--python",
        default=str(DEFAULT_PYTHON),
        help="Python interpreter that runs the MCP server.",
    )
    options = parser.parse_args()

    python = Path(options.python)
    if not python.exists():
        print(f"ERROR: interpreter not found: {python}")
        return 1

    print(f"Registering ansys-rocky (backend={options.backend}, python={python})")
    register_claude_code(python, options.backend)
    register_claude_desktop(python, options.backend)
    register_codex(python, options.backend)
    print(
        "\nMiniMax Code is managed by its own runtime; ask the assistant to "
        "register the server, or edit ~/.minimax/mcp.json."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
