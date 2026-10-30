"""Tests for the standalone packaging of the Rocky MCP server.

The point of 0.2.5 is that the package installs and runs on its own: no other
Ansys distribution is required, and the optional pieces fail with an
actionable message instead of a traceback.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"


def _metadata() -> dict:
    """Return the parsed pyproject metadata."""
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


def test_no_ansys_package_is_a_hard_dependency() -> None:
    """The core dependencies contain no Ansys distribution."""
    dependencies = _metadata()["project"]["dependencies"]
    assert not [name for name in dependencies if name.lower().startswith("ansys")], (
        f"The core dependencies must not require an Ansys package: {dependencies}"
    )


def test_the_optional_dependencies_are_extras() -> None:
    """The Rocky client and Matplotlib are optional extras."""
    extras = _metadata()["project"]["optional-dependencies"]
    assert any("ansys-rocky-core" in name for name in extras["rocky"])
    assert any("matplotlib" in name for name in extras["plot"])
    assert set(extras["all"]) == {name for group in ("rocky", "plot") for name in extras[group]}


def test_importing_the_package_loads_no_ansys_module() -> None:
    """Importing the server must not pull in another Ansys distribution."""
    code = (
        "import sys, ansys_rocky_mcp;"
        "loaded = [m for m in sys.modules if m.startswith('ansys.')];"
        "print(loaded)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(ROOT),
    )
    assert result.stdout.strip() == "[]", result.stdout


def test_the_foundation_is_vendored_with_its_license() -> None:
    """The vendored foundation keeps the upstream Apache-2.0 license."""
    foundation = ROOT / "src" / "ansys_rocky_mcp" / "_foundation"
    for module in ("context.py", "helpers.py", "logging_config.py", "server.py", "tools.py"):
        assert (foundation / module).is_file(), module
    license_text = (foundation / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text
    assert (ROOT / "NOTICE").is_file()


def test_the_notice_names_the_vendored_project() -> None:
    """The NOTICE records where the vendored code came from."""
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "ansys-common-mcp" in notice
    assert "Apache License 2.0" in notice


def test_the_setup_command_is_part_of_the_package() -> None:
    """The client registration ships with the package."""
    from ansys_rocky_mcp import clients

    assert clients.CLIENTS
    assert callable(clients.register_all)
    assert callable(clients.verify_all)


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Point the client detection at a temporary home directory."""
    home_path = tmp_path / "home"
    (home_path / ".codex").mkdir(parents=True)
    (home_path / ".codex" / "config.toml").write_text(
        'model = "gpt"\n\n[mcp_servers.other]\ncommand = "x"\n', encoding="utf-8"
    )
    (home_path / ".minimax").mkdir(parents=True)
    (home_path / ".minimax" / "mcp.json").write_text(
        json.dumps({"mcpServers": {"other": {"command": "x"}}}, indent=2), encoding="utf-8"
    )
    appdata = tmp_path / "appdata"
    (appdata / "Claude").mkdir(parents=True)
    (appdata / "Claude" / "claude_desktop_config.json").write_text(
        json.dumps({"mcpServers": {"other": {"command": "x"}}}, indent=2), encoding="utf-8"
    )
    (appdata / "Cursor" / "User").mkdir(parents=True)
    (appdata / "Cursor" / "User" / "settings.json").write_text(
        json.dumps({"window.autoDetectColorScheme": True}, indent=4), encoding="utf-8"
    )
    monkeypatch.setenv("HOME", str(home_path))
    monkeypatch.setenv("USERPROFILE", str(home_path))
    monkeypatch.setenv("APPDATA", str(appdata))
    return home_path, appdata


def test_registration_writes_every_client_config(home) -> None:
    """The server is added to the JSON and TOML configurations."""
    from ansys_rocky_mcp import clients

    reports = clients.register_all(python="/usr/bin/python3", backend="mock")
    by_name = {report.name: report for report in reports}

    desktop = by_name["Claude Desktop"]
    assert desktop.registered is True
    data = json.loads(desktop.path.read_text(encoding="utf-8"))
    assert data["mcpServers"]["ansys-rocky"]["args"][-2:] == ["--backend", "mock"]
    assert data["mcpServers"]["other"] == {"command": "x"}, "other servers must survive"

    minimax = by_name["MiniMax Code"]
    assert minimax.registered is True
    assert (
        json.loads(minimax.path.read_text(encoding="utf-8"))["mcpServers"]["ansys-rocky"]["command"]
        == "/usr/bin/python3"
    )

    cursor = by_name["Cursor"]
    cursor_data = json.loads(cursor.path.read_text(encoding="utf-8"))
    assert "ansys-rocky" in cursor_data["mcpServers"]
    assert cursor_data["window.autoDetectColorScheme"] is True, "other settings must survive"

    codex = by_name["Codex"]
    assert codex.registered is True
    codex_text = codex.path.read_text(encoding="utf-8")
    assert "[mcp_servers.ansys-rocky]" in codex_text
    assert "[mcp_servers.other]" in codex_text, "other servers must survive"


def test_registration_is_idempotent(home) -> None:
    """Running the registration twice leaves the same configuration."""
    from ansys_rocky_mcp import clients

    clients.register_all(python="/usr/bin/python3", backend="mock")
    first = clients._claude_desktop_path().read_text(encoding="utf-8")
    reports = clients.register_all(python="/usr/bin/python3", backend="mock")
    second = clients._claude_desktop_path().read_text(encoding="utf-8")

    assert first == second
    assert all(not report.changed for report in reports)


def test_registration_backs_up_the_file(home) -> None:
    """The configuration file is backed up before it is changed."""
    from ansys_rocky_mcp import clients

    path = clients._claude_desktop_path()
    clients.register_all(python="/usr/bin/python3", backend="mock")
    assert path.with_suffix(path.suffix + ".bak").exists()


def test_a_json_config_with_comments_is_left_untouched(home) -> None:
    """A configuration that cannot be parsed is never rewritten."""
    from ansys_rocky_mcp import clients

    path = clients._cursor_path()
    original = '{\n    // a comment\n    "window.autoDetectColorScheme": true\n}\n'
    path.write_text(original, encoding="utf-8")

    reports = clients.register_all(python="/usr/bin/python3", backend="mock")
    cursor = next(report for report in reports if report.name == "Cursor")

    assert cursor.registered is False
    assert path.read_text(encoding="utf-8") == original


def test_verify_reports_without_changing(home) -> None:
    """Verifying the clients does not modify their configuration."""
    from ansys_rocky_mcp import clients

    path = clients._claude_desktop_path()
    before = path.read_text(encoding="utf-8")
    reports = clients.verify_all()
    after = path.read_text(encoding="utf-8")

    assert before == after
    assert all(not report.changed for report in reports)


def test_the_server_can_be_removed_again(home) -> None:
    """Removing the server leaves the other clients untouched."""
    from ansys_rocky_mcp import clients

    clients.register_all(python="/usr/bin/python3", backend="mock")
    reports = clients.remove_all()

    desktop = json.loads(clients._claude_desktop_path().read_text(encoding="utf-8"))
    assert "ansys-rocky" not in desktop["mcpServers"]
    assert desktop["mcpServers"]["other"] == {"command": "x"}, "other servers must survive"

    codex = clients._codex_path().read_text(encoding="utf-8")
    assert "[mcp_servers.ansys-rocky]" not in codex
    assert "[mcp_servers.other]" in codex, "other servers must survive"

    assert all(report.changed for report in reports if report.name != "Claude Code")


def test_removing_twice_is_harmless(home) -> None:
    """Removing a server that is not there does nothing."""
    from ansys_rocky_mcp import clients

    clients.remove_all()
    before = clients._claude_desktop_path().read_text(encoding="utf-8")
    reports = clients.remove_all()
    after = clients._claude_desktop_path().read_text(encoding="utf-8")

    assert before == after
    assert all(not report.changed for report in reports)
