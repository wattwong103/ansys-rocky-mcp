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
CURSOR_SETTINGS = Path(os.path.expandvars(r"%APPDATA%\Cursor\User\settings.json"))
MINIMAX_CONFIG = Path(os.path.expandvars(r"%USERPROFILE%\.minimax\mcp.json"))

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


def claude_desktop_running() -> bool:
    """Return whether the Claude Desktop application is currently running.

    A running Claude Desktop rewrites its configuration file when it exits,
    which drops any entry added while it is open.
    """
    if os.name != "nt":
        return False
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq claude.exe", "/NH"],
        capture_output=True,
        text=True,
        check=False,
    )
    return "claude" in result.stdout.lower()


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
    if claude_desktop_running():
        print(
            "     WARNING: Claude Desktop is running. It rewrites this file when it "
            "exits and will drop this entry.\n"
            "              Quit Claude Desktop, run this script again, then start it."
        )
    return True


def register_cursor(python: Path, backend: str) -> bool:
    """Add the server to the Cursor settings."""
    if not CURSOR_SETTINGS.exists():
        print(f"SKIP Cursor: {CURSOR_SETTINGS} not found")
        return False

    text = CURSOR_SETTINGS.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # settings.json may be JSONC with comments; rewriting it would destroy
        # them, so refuse rather than damage the file.
        print(
            "SKIP Cursor: settings.json contains comments, so it was left untouched. "
            "Add the entry by hand."
        )
        return False

    shutil.copy2(CURSOR_SETTINGS, CURSOR_SETTINGS.with_suffix(".json.bak"))
    command, args = _python_command(python)
    data.setdefault("mcpServers", {})["ansys-rocky"] = {
        "command": command,
        "args": [*args, "--backend", backend],
    }
    CURSOR_SETTINGS.write_text(
        json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"OK   Cursor          {CURSOR_SETTINGS}")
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


def verify() -> int:
    """Report the registration state of every MCP client on this machine."""
    print(f"{'client':<16}{'config':<12}state")
    print("-" * 58)

    def report(name: str, path: Path, reader: str) -> None:
        if not path.exists():
            print(f"{name:<16}{'-':<12}no config file")
            return
        try:
            present = reader()
        except Exception as exc:
            print(f"{name:<16}{'-':<12}unreadable ({exc})")
            return
        state = "REGISTERED" if present else "MISSING"
        print(f"{name:<16}{path.name:<12}{state}")

    def json_reader(path: Path, section: str):
        def read() -> bool:
            data = json.loads(path.read_text(encoding="utf-8"))
            return "ansys-rocky" in data.get(section, {})

        return read

    report("Claude Code", CLAUDE_CODE_CONFIG, json_reader(CLAUDE_CODE_CONFIG, "mcpServers"))
    report("Claude Desktop", CLAUDE_DESKTOP, json_reader(CLAUDE_DESKTOP, "mcpServers"))
    report("Cursor", CURSOR_SETTINGS, json_reader(CURSOR_SETTINGS, "mcpServers"))
    report("MiniMax Code", MINIMAX_CONFIG, json_reader(MINIMAX_CONFIG, "mcpServers"))

    if CODEX_CONFIG.exists():
        try:
            import tomllib

            data = tomllib.loads(CODEX_CONFIG.read_text(encoding="utf-8"))
            state = "REGISTERED" if "ansys-rocky" in data.get("mcp_servers", {}) else "MISSING"
        except Exception as exc:
            state = f"unreadable ({exc})"
        print(f"{'Codex':<16}{CODEX_CONFIG.name:<12}{state}")
    else:
        print(f"{'Codex':<16}{'-':<12}no config file")

    if claude_desktop_running():
        print(
            "\nClaude Desktop is running. It rewrites its configuration on exit and "
            "will drop the entry;\nquit it and run this script again to make it stick."
        )
    return 0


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
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Only report the registration state of every client.",
    )
    options = parser.parse_args()

    if options.verify:
        return verify()

    python = Path(options.python)
    if not python.exists():
        print(f"ERROR: interpreter not found: {python}")
        return 1

    print(f"Registering ansys-rocky (backend={options.backend}, python={python})")
    register_claude_code(python, options.backend)
    register_claude_desktop(python, options.backend)
    register_cursor(python, options.backend)
    register_codex(python, options.backend)
    print(
        "\nMiniMax Code is managed by its own runtime; ask the assistant to "
        "register the server, or edit ~/.minimax/mcp.json."
    )
    print("\nRun with --verify to confirm the state of every client.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
