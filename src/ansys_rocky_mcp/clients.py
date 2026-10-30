"""Detection and registration of the Rocky MCP server with MCP clients.

The module ships with the package so that a user who installed it can run
``ansys-rocky-mcp setup`` instead of hand-editing JSON and TOML.

Every registration is idempotent and backs up the file it touches. A file
that cannot be parsed (a JSONC file with comments, for example) is left
untouched rather than rewritten.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

__all__ = [
    "ClientReport",
    "detect_clients",
    "register_all",
    "remove_all",
    "verify_all",
]

#: Interpreter that runs the server, when it differs from the current one.
_python_override: str | None = None

#: Backend the registered server should use.
_backend_override: str | None = None


def _home() -> Path:
    """Return the user home directory."""
    return Path(os.path.expanduser("~"))


def _appdata(name: str) -> Path:
    """Return a path inside the roaming application data directory."""
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / name
    return _home() / f".{name.lower()}"


@dataclass
class ClientReport:
    """The result of registering with, or inspecting, one client."""

    name: str
    path: Path | None = None
    registered: bool = False
    changed: bool = False
    detail: str = ""
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable view of the report."""
        return {
            "name": self.name,
            "path": str(self.path) if self.path else None,
            "registered": self.registered,
            "changed": self.changed,
            "detail": self.detail,
            "notes": list(self.notes),
        }


def _server_arguments() -> tuple[str, list[str]]:
    """Return the command and arguments that start the MCP server."""
    args = ["-m", "ansys_rocky_mcp"]
    if _backend_override:
        args += ["--backend", _backend_override]
    return (_python_override or sys.executable, args)


# ----------------------------------------------------------------------
# Configuration file locations
# ----------------------------------------------------------------------
def _claude_desktop_path() -> Path:
    return _appdata("Claude") / "claude_desktop_config.json"


def _claude_code_path() -> Path:
    return _home() / ".claude.json"


def _minimax_path() -> Path:
    return _home() / ".minimax" / "mcp.json"


def _cursor_path() -> Path:
    return _appdata("Cursor") / "User" / "settings.json"


def _codex_path() -> Path:
    return _home() / ".codex" / "config.toml"


def _claude_executable() -> Path | None:
    """Return the Claude Code executable, when it is installed."""
    candidates = [
        _appdata("npm") / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe",
        Path("/usr/local/bin/claude"),
        Path("/usr/bin/claude"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


# ----------------------------------------------------------------------
# Registration
# ----------------------------------------------------------------------
def _register_json_client(
    name: str, path: Path, entry: dict[str, Any], indent: int = 2
) -> ClientReport:
    """Add the server to a JSON configuration file."""
    report = ClientReport(name=name, path=path)
    if not path.exists():
        report.detail = "not installed"
        return report

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        report.detail = "config is not plain JSON; left untouched"
        return report

    servers = data.setdefault("mcpServers", {})
    if servers.get("ansys-rocky") == entry:
        report.registered = True
        report.detail = "already registered"
        return report

    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    servers["ansys-rocky"] = entry
    path.write_text(json.dumps(data, indent=indent, ensure_ascii=False) + "\n", encoding="utf-8")
    report.registered = True
    report.changed = True
    report.detail = "registered"
    return report


def _claude_desktop() -> ClientReport:
    """Register with Claude Desktop."""
    command, args = _server_arguments()
    return _register_json_client(
        "Claude Desktop",
        _claude_desktop_path(),
        {"command": command, "args": args},
    )


def _claude_code() -> ClientReport:
    """Register with Claude Code."""
    report = ClientReport(name="Claude Code", path=_claude_code_path())
    executable = _claude_executable()
    if executable is None:
        report.detail = "the 'claude' executable was not found"
        return report

    command, args = _server_arguments()
    subprocess.run(
        [str(executable), "mcp", "remove", "ansys-rocky", "--scope", "user"],
        capture_output=True,
        text=True,
        check=False,
    )
    result = subprocess.run(
        [str(executable), "mcp", "add", "--scope", "user", "ansys-rocky", "--", command, *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        report.detail = (result.stderr or result.stdout).strip()[:200]
        return report

    report.registered = True
    report.changed = True
    report.detail = "registered"
    return report


def _minimax_code() -> ClientReport:
    """Register with MiniMax Code."""
    command, args = _server_arguments()
    return _register_json_client(
        "MiniMax Code",
        _minimax_path(),
        {"type": "stdio", "command": command, "args": args},
    )


def _cursor() -> ClientReport:
    """Register with Cursor."""
    command, args = _server_arguments()
    return _register_json_client(
        "Cursor",
        _cursor_path(),
        {"command": command, "args": args},
        indent=4,
    )


def _codex() -> ClientReport:
    """Register with the Codex CLI."""
    path = _codex_path()
    report = ClientReport(name="Codex", path=path)
    if not path.exists():
        report.detail = "not installed"
        return report

    text = path.read_text(encoding="utf-8")
    command, args = _server_arguments()
    arg_list = ", ".join(f'"{argument}"' for argument in args)
    block = (
        "\n[mcp_servers.ansys-rocky]\n"
        f'command = "{command.replace(chr(92), chr(92) * 2)}"\n'
        f"args = [{arg_list}]\n"
        "startup_timeout_sec = 90\n"
        "tool_timeout_sec = 600\n"
    )

    kept: list[str] = []
    skipping = False
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("["):
            skipping = stripped == "[mcp_servers.ansys-rocky]"
        if not skipping:
            kept.append(line)
    body = "".join(kept).rstrip("\n") + "\n"

    if body + block == text:
        report.registered = True
        report.detail = "already registered"
        return report

    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(body + block, encoding="utf-8")
    report.registered = True
    report.changed = True
    report.detail = "registered"
    return report


#: The clients the setup command knows about.
CLIENTS = (_claude_code, _claude_desktop, _minimax_code, _cursor, _codex)

#: The configuration file of each client.
_PATHS = {
    "Claude Code": _claude_code_path,
    "Claude Desktop": _claude_desktop_path,
    "MiniMax Code": _minimax_path,
    "Cursor": _cursor_path,
    "Codex": _codex_path,
}


def detect_clients() -> list[ClientReport]:
    """Report which MCP clients are installed, without changing anything."""
    reports = []
    for name, path_function in _PATHS.items():
        path = path_function()
        reports.append(
            ClientReport(
                name=name,
                path=path,
                registered=path.exists(),
                detail="installed" if path.exists() else "not installed",
            )
        )
    return reports


def register_all(python: str | None = None, backend: str | None = None) -> list[ClientReport]:
    """Register the server with every installed client.

    Parameters
    ----------
    python : str | None, default: None
        Interpreter that runs the server. Defaults to the current one.
    backend : str | None, default: None
        Backend the registered server should use, for example ``"mock"``.

    Returns
    -------
    list[ClientReport]
        One report per client.

    """
    global _python_override, _backend_override  # noqa: PLW0603
    if python:
        _python_override = python
    if backend:
        _backend_override = backend
    return [client() for client in CLIENTS]


def remove_all() -> list[ClientReport]:
    """Remove the server from every client configuration.

    Returns
    -------
    list[ClientReport]
        One report per client.

    """
    reports = []
    for name, path_function in _PATHS.items():
        path = path_function()
        report = ClientReport(name=name, path=path)
        if not path.exists():
            report.detail = "not installed"
            reports.append(report)
            continue

        if path.suffix == ".toml":
            text = path.read_text(encoding="utf-8")
            kept: list[str] = []
            skipping = False
            removed = False
            for line in text.splitlines(keepends=True):
                stripped = line.strip()
                if stripped.startswith("["):
                    skipping = stripped == "[mcp_servers.ansys-rocky]"
                    removed = removed or skipping
                if not skipping:
                    kept.append(line)
            if removed:
                shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
                path.write_text("".join(kept).rstrip("\n") + "\n", encoding="utf-8")
                report.changed = True
            report.detail = "removed" if removed else "not registered"
            reports.append(report)
            continue

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            report.detail = "config is not plain JSON; left untouched"
            reports.append(report)
            continue

        servers = data.get("mcpServers", {})
        if "ansys-rocky" in servers:
            del servers["ansys-rocky"]
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            report.changed = True
            report.detail = "removed"
        else:
            report.detail = "not registered"
        reports.append(report)
    return reports


def verify_all() -> list[ClientReport]:
    """Report the registration state of every client, without changing anything."""
    reports = []
    for name, path_function in _PATHS.items():
        path = path_function()
        reports.append(_read_state(ClientReport(name=name, path=path)))
    return reports


def _read_state(report: ClientReport) -> ClientReport:
    """Read the registration state of a client from its configuration file."""
    path = report.path
    if path is None or not path.exists():
        report.registered = False
        report.detail = "not installed"
        return report

    if path.suffix == ".toml":
        try:
            import tomllib

            data = tomllib.loads(path.read_text(encoding="utf-8"))
            report.registered = "ansys-rocky" in data.get("mcp_servers", {})
        except Exception:
            report.registered = False
        report.detail = "registered" if report.registered else "not registered"
        return report

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        report.registered = False
        report.detail = "config is not plain JSON"
        return report

    report.registered = "ansys-rocky" in data.get("mcpServers", {})
    report.detail = "registered" if report.registered else "not registered"
    return report
