"""Tests for the 0.3.0 tool additions: SPH, geometry analysis and processes."""

from __future__ import annotations

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError


async def test_fluid_material_is_created(study: Client) -> None:
    """A fluid material is created with its viscosity."""
    result = await study.call_tool(
        "rocky_create_material",
        {"name": "Water", "kind": "fluid", "density": 1000.0, "viscosity": 0.001},
    )
    assert result.data["kind"] == "fluid"
    assert result.data["material_id"] == "material_1"
    assert result.data["density"] == pytest.approx(1000.0)


async def test_material_kind_is_validated(study: Client) -> None:
    """An unknown material kind is rejected."""
    with pytest.raises(ToolError, match="Unknown material kind"):
        await study.call_tool("rocky_create_material", {"name": "X", "kind": "plasma"})


async def test_sph_settings_are_applied(study: Client) -> None:
    """SPH is enabled and bound to a fluid material."""
    await study.call_tool(
        "rocky_create_material", {"name": "Water", "kind": "fluid", "viscosity": 0.001}
    )
    result = await study.call_tool(
        "rocky_set_sph_settings",
        {"enabled": True, "fluid_material": "Water", "eulerian_solution": True},
    )
    assert result.data["applied"]["enabled"] is True
    assert result.data["applied"]["fluid_material"] == "Water"
    assert result.data["enabled"] is True


async def test_fluid_inlet_is_created(study: Client) -> None:
    """A fluid inlet is attached to a surface."""
    objects = await study.call_tool("rocky_list_processes")
    surface_id = next(
        entry["id"]
        for entry in objects.data["registered_objects"]
        if entry["category"] == "surface"
    )
    result = await study.call_tool(
        "rocky_create_fluid_inlet",
        {
            "surface_id": surface_id,
            "name": "My Fluid Inlet",
            "boundary_condition": "velocity",
            "velocity": 1.0,
            "temperature": 150.0,
            "stop_time": 10.0,
        },
    )
    assert result.data["boundary_condition"] == "velocity"
    assert result.data["inlet_id"].startswith("inlet_")


async def test_geometries_are_listed(study: Client, tmp_path) -> None:
    """The imported geometries and their bounding box are reported."""
    geometry = tmp_path / "tray.stl"
    geometry.write_text("solid tray\nendsolid tray\n", encoding="utf-8")
    await study.call_tool("rocky_import_wall", {"path": str(geometry)})

    result = await study.call_tool("rocky_list_geometries")
    assert result.data["number_of_geometries"] >= 1
    assert result.data["bounding_box"] is not None


async def test_geometry_grid_functions_are_listed(study: Client, tmp_path) -> None:
    """The grid functions of a geometry carry their location."""
    geometry = tmp_path / "tray.stl"
    geometry.write_text("solid tray\nendsolid tray\n", encoding="utf-8")
    imported = await study.call_tool("rocky_import_wall", {"path": str(geometry)})
    name = imported.data["walls"][0]["name"]

    result = await study.call_tool("rocky_get_geometry_grid_functions", {"geometry": name})
    functions = result.data["grid_functions"][name]
    assert functions
    assert {entry["location"] for entry in functions} == {"node", "cell"}


async def test_unknown_geometry_is_reported(study: Client) -> None:
    """An unknown geometry names the available ones."""
    with pytest.raises(ToolError, match="Unknown geometry"):
        await study.call_tool("rocky_get_geometry_grid_functions", {"geometry": "nope"})


async def test_geometry_data_is_exported(study: Client, tmp_path) -> None:
    """The per-node data of a geometry is written to a CSV file."""
    geometry = tmp_path / "tray.stl"
    geometry.write_text("solid tray\nendsolid tray\n", encoding="utf-8")
    imported = await study.call_tool("rocky_import_wall", {"path": str(geometry)})
    name = imported.data["walls"][0]["name"]

    target = tmp_path / "boundary.csv"
    result = await study.call_tool(
        "rocky_export_geometry_data",
        {"geometry": name, "path": str(target), "grid_functions": ["Coordinate : Nodal : X"]},
    )
    assert result.data["exists"] is True
    assert result.data["number_of_rows"] > 0
    assert target.exists()


async def test_cube_process_is_created(study: Client) -> None:
    """A cube selection is created with its size and center."""
    result = await study.call_tool(
        "rocky_create_cube_process",
        {"size": [1.0, 2.0, 3.0], "center": [0.0, 0.0, 0.0], "name": "My Cube"},
    )
    assert result.data["kind"] == "cube"
    assert result.data["name"] == "My Cube"


async def test_property_process_is_created(study: Client) -> None:
    """A property filter on a grid function is created."""
    result = await study.call_tool(
        "rocky_create_property_process",
        {
            "grid_function": "Particle Group",
            "name": "pf_mixing",
            "filter_type": "Value",
            "cut_value": 1.0,
        },
    )
    assert result.data["grid_function"] == "Particle Group"
    assert result.data["filter_type"] == "Value"
    assert result.data["name"] == "pf_mixing"


async def test_property_process_validates_the_filter_type(study: Client) -> None:
    """An unknown filter type is rejected."""
    with pytest.raises(ToolError, match="Unknown filter type"):
        await study.call_tool(
            "rocky_create_property_process",
            {"grid_function": "Particle Group", "filter_type": "Colour"},
        )


async def test_eulerian_statistics_are_created(study: Client) -> None:
    """An Eulerian statistics process records its divisions."""
    result = await study.call_tool(
        "rocky_create_eulerian_statistics", {"divisions": [4, 4, 4], "name": "es_mixing"}
    )
    assert result.data["divisions"] == [4, 4, 4]
    assert result.data["name"] == "es_mixing"
    assert "Sum" in result.data["available_operations"]


async def test_eulerian_statistics_validates_the_divisions(study: Client) -> None:
    """The divisions must have three values."""
    with pytest.raises(ToolError, match="three values"):
        await study.call_tool("rocky_create_eulerian_statistics", {"divisions": [4, 4]})
