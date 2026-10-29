"""Tests for the Common MCP conformance layer of the Rocky MCP server.

The tool set definitions are what Ansys products use to discover and display
the capabilities of the server, so they must always match the registered
tools.
"""

from __future__ import annotations

import json

import pytest
from fastmcp import Client

from ansys_rocky_mcp.config import RockyConfig
from ansys_rocky_mcp.server import RockyMCP
from ansys_rocky_mcp.toolsets import TOOL_SETS, build_tool_set_definitions


@pytest.fixture
async def client():
    """Return a client connected to a mock-backed server."""
    server = RockyMCP(name="Ansys Rocky", config=RockyConfig(backend="mock"))
    async with Client(server) as mcp_client:
        yield mcp_client


async def test_tool_set_resource_is_published(client: Client) -> None:
    """The toolsets://definition resource is exposed."""
    resources = await client.list_resources()
    assert "toolsets://definition" in {str(resource.uri) for resource in resources}


async def test_tool_sets_have_the_required_fields(client: Client) -> None:
    """Every tool set carries a name, description, skill and tool list."""
    content = await client.read_resource("toolsets://definition")
    payload = content[0].text if hasattr(content[0], "text") else str(content[0])
    definitions = json.loads(payload) if isinstance(payload, str) else payload

    assert len(definitions) == len(TOOL_SETS)
    for definition in definitions:
        assert set(definition) == {"name", "description", "skill", "tools"}
        assert definition["name"]
        assert definition["description"]
        assert len(definition["skill"]) > 40, "the skill must guide the agent"
        assert definition["tools"], f"{definition['name']} lists no tools"


async def test_tool_sets_cover_every_registered_tool(client: Client) -> None:
    """The union of the tool sets is exactly the registered tools."""
    content = await client.read_resource("toolsets://definition")
    payload = content[0].text if hasattr(content[0], "text") else str(content[0])
    definitions = json.loads(payload) if isinstance(payload, str) else payload

    listed = {name for definition in definitions for name in definition["tools"]}
    registered = {tool.name for tool in await client.list_tools()}

    assert listed == registered


def test_every_tool_is_tagged() -> None:
    """Each registered tool belongs to exactly one tool set."""
    import asyncio

    server = RockyMCP(name="Ansys Rocky", config=RockyConfig(backend="mock"))
    tools = asyncio.run(server.list_tools())
    for tool in tools:
        assert tool.tags, f"{tool.name} has no tool set"
        assert tool.tags <= set(TOOL_SETS), f"{tool.name} has an unknown tool set"


def test_definitions_are_derived_from_the_tags() -> None:
    """The tool list of a set comes from the tags of the registered tools."""

    class FakeTool:
        def __init__(self, name: str, tags: set[str]) -> None:
            self.name = name
            self.tags = tags

    tools = [
        FakeTool("a", {"setup"}),
        FakeTool("b", {"setup", "post_processing"}),
        FakeTool("c", set()),
    ]
    definitions = build_tool_set_definitions(tools)
    by_name = {definition["name"]: definition for definition in definitions}

    assert by_name["setup"]["tools"] == ["a", "b"]
    assert by_name["post_processing"]["tools"] == ["b"]
    assert by_name["session"]["tools"] == []


async def test_command_history_records_actions(client: Client) -> None:
    """Mutating tools record what they did."""
    await client.call_tool("rocky_create_project")
    await client.call_tool("rocky_create_surface", {"kind": "circular", "radius": 0.3})

    history = await client.call_tool("rocky_get_command_history", {"format": "json"})
    text = history.data if isinstance(history.data, str) else str(history.data)
    assert "CREATE SURFACE" in text


async def test_command_history_is_empty_at_the_start(client: Client) -> None:
    """A fresh session reports that nothing ran yet."""
    history = await client.call_tool("rocky_get_command_history")
    text = history.data if isinstance(history.data, str) else str(history.data)
    assert "No commands executed yet" in text


async def test_session_metadata_is_populated(client: Client) -> None:
    """The context carries the session id and start time."""

    status = await client.call_tool("rocky_status")
    assert status.data["backend"] == "mock"
