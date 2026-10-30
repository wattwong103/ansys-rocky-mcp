"""Tests that keep the documentation honest.

The tool reference is generated from the registered tools, so it must always
match the code. The hand-written guides must link to files that exist.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REFERENCE = DOCS / "tool-reference.md"
GENERATOR = ROOT / "scripts" / "generate_tool_reference.py"

#: Every guide the documentation index links to.
GUIDES = [
    "getting-started.md",
    "user-guide.md",
    "tool-reference.md",
    "prompts.md",
    "cli.md",
    "troubleshooting.md",
    "mcp-clients.md",
    "README.md",
]

LINK = re.compile(r"\[[^\]]+\]\(([^)#]+\.md)(?:#[^)]*)?\)")


def test_the_tool_reference_is_current() -> None:
    """The generated reference matches the registered tools."""
    result = subprocess.run(
        [sys.executable, str(GENERATOR), "--check"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(ROOT),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_tool_reference_lists_every_tool() -> None:
    """Every registered tool appears in the reference."""
    import asyncio

    from ansys_rocky_mcp.config import RockyConfig
    from ansys_rocky_mcp.server import RockyMCP

    server = RockyMCP(name="Ansys Rocky", config=RockyConfig(backend="mock"))
    tools = asyncio.run(server.list_tools())
    reference = REFERENCE.read_text(encoding="utf-8")

    for tool in tools:
        assert f"### {tool.name}" in reference, f"{tool.name} is missing from the reference"
        assert f"[`{tool.name}`]" in reference, f"{tool.name} is not linked from a tool set"


@pytest.mark.parametrize("guide", GUIDES)
def test_the_guide_exists(guide: str) -> None:
    """Every guide the index links to is present."""
    assert (DOCS / guide).is_file(), f"docs/{guide} is missing"


def test_every_documentation_link_resolves() -> None:
    """No guide links to a file that does not exist."""
    broken = []
    for guide in DOCS.rglob("*.md"):
        for target in LINK.findall(guide.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://")):
                continue
            if not (guide.parent / target).exists():
                broken.append(f"{guide.relative_to(ROOT)} -> {target}")
    assert not broken, "Broken documentation links:\n" + "\n".join(broken)


def test_the_readme_links_the_guides() -> None:
    """The README points at the documentation index."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/getting-started.md" in readme
    assert "docs/tool-reference.md" in readme
    assert "docs/README.md" in readme


def test_the_documentation_index_links_every_guide() -> None:
    """The documentation index lists every guide."""
    index = (DOCS / "README.md").read_text(encoding="utf-8")
    for guide in GUIDES:
        if guide == "README.md":
            continue
        assert guide in index, f"the index does not link {guide}"


def test_the_agent_guide_exists() -> None:
    """The repository carries a guide for agents working on it."""
    guide = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "_foundation" in guide, "the guide must warn about the vendored foundation"
    assert "tool-reference" in guide, "the guide must explain the generated reference"
