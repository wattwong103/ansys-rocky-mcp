"""Tests for the 0.2.0 tool additions: physics, materials, boundaries and export."""

from __future__ import annotations

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError


async def test_physics_sets_gravity_and_models(study: Client) -> None:
    """Gravity and the contact models are applied and reported back."""
    result = await study.call_tool(
        "rocky_set_physics",
        {
            "gravity_y": -9.81,
            "normal_force_model": "linear_hysteresis",
            "restitution_model": "constant",
            "rolling_resistance_model": "type_3",
            "tangential_force_model": "elastic_coulomb",
        },
    )
    assert result.data["applied"]["gravity_y"] == pytest.approx(-9.81)
    assert result.data["gravity"]["y"] == pytest.approx(-9.81)
    assert "normal_force_model" in result.data["valid_models"]
    assert "linear_hysteresis" in result.data["valid_models"]["normal_force_model"]


async def test_physics_requires_a_setting(study: Client) -> None:
    """An empty physics call is rejected."""
    with pytest.raises(ToolError, match="at least one physics setting"):
        await study.call_tool("rocky_set_physics", {})


async def test_material_is_created_and_referenced(study: Client) -> None:
    """A material is created and gets an identifier."""
    result = await study.call_tool(
        "rocky_create_material",
        {"name": "Granite", "density": 2700.0, "youngs_modulus": 5e10, "poisson_ratio": 0.25},
    )
    assert result.data["material_id"] == "material_1"
    assert result.data["density"] == pytest.approx(2700.0)


async def test_material_interaction_is_applied(study: Client) -> None:
    """Friction and restitution are set on the material pair."""
    first = await study.call_tool("rocky_create_material", {"name": "Granite"})
    second = await study.call_tool("rocky_create_material", {"name": "Steel"})
    result = await study.call_tool(
        "rocky_set_material_interaction",
        {
            "material_a": first.data["material_id"],
            "material_b": second.data["material_id"],
            "static_friction": 0.6,
            "dynamic_friction": 0.45,
            "restitution": 0.15,
        },
    )
    assert result.data["static_friction"] == pytest.approx(0.6)
    assert result.data["dynamic_friction"] == pytest.approx(0.45)
    assert result.data["restitution"] == pytest.approx(0.15)


async def test_particle_properties_are_applied(study: Client) -> None:
    """Shape, material and rolling resistance reach the particle."""
    objects = await study.call_tool("rocky_list_processes")
    particle_id = next(
        entry["id"]
        for entry in objects.data["registered_objects"]
        if entry["category"] == "particle"
    )
    result = await study.call_tool(
        "rocky_set_particle_properties",
        {
            "particle_id": particle_id,
            "shape": "polyhedron",
            "material": "Default Particles",
            "rolling_resistance": 0.1,
            "number_of_corners": 14,
            "horizontal_aspect_ratio": 0.5,
            "vertical_aspect_ratio": 1.5,
        },
    )
    assert result.data["applied"]["shape"] == "polyhedron"
    assert result.data["shape"] == "polyhedron"


async def test_size_distribution_is_set(study: Client) -> None:
    """A sieve distribution is written to the particle."""
    objects = await study.call_tool("rocky_list_processes")
    particle_id = next(
        entry["id"]
        for entry in objects.data["registered_objects"]
        if entry["category"] == "particle"
    )
    result = await study.call_tool(
        "rocky_set_size_distribution",
        {
            "particle_id": particle_id,
            "model": "custom",
            "sizes": [0.1, 0.05, 0.025],
            "cumulative_percent": [100, 75, 20],
        },
    )
    assert result.data["model"] == "custom"
    assert result.data["sizes_m"] == pytest.approx([0.1, 0.05, 0.025])
    assert result.data["cumulative_percent"] == pytest.approx([100, 75, 20])


async def test_size_distribution_needs_sizes_and_percentages(study: Client) -> None:
    """A custom table needs both the sizes and the cumulative percentages."""
    objects = await study.call_tool("rocky_list_processes")
    particle_id = next(
        entry["id"]
        for entry in objects.data["registered_objects"]
        if entry["category"] == "particle"
    )
    with pytest.raises(ToolError, match="must be given together"):
        await study.call_tool(
            "rocky_set_size_distribution",
            {"particle_id": particle_id, "model": "custom", "sizes": [0.1]},
        )


async def test_wall_properties_are_applied(study: Client, tmp_path) -> None:
    """The boundary mass, translation and material reach the wall."""
    geometry = tmp_path / "tray.stl"
    geometry.write_text("solid tray\nendsolid tray\n", encoding="utf-8")
    imported = await study.call_tool("rocky_import_wall", {"path": str(geometry)})
    wall_id = imported.data["wall_ids"][0]

    result = await study.call_tool(
        "rocky_set_wall_properties",
        {
            "wall_id": wall_id,
            "name": "my tray",
            "boundary_mass": 100.0,
            "translation": [5.7, -2.0, 0.0],
            "material": "Default Boundary",
            "temperature": 293.15,
        },
    )
    assert result.data["applied"]["boundary_mass"] == pytest.approx(100.0)
    assert result.data["applied"]["translation"] == [5.7, -2.0, 0.0]


async def test_surface_orientation_is_applied(study: Client) -> None:
    """The orientation of a surface is set from angles."""
    objects = await study.call_tool("rocky_list_processes")
    surface_id = next(
        entry["id"]
        for entry in objects.data["registered_objects"]
        if entry["category"] == "surface"
    )
    result = await study.call_tool(
        "rocky_set_surface_properties",
        {"surface_id": surface_id, "orientation_angles": [0.0, 0.0, 90.0]},
    )
    assert result.data["applied"]["orientation_angles"] == [0.0, 0.0, 90.0]


async def test_inlet_properties_are_applied(study: Client) -> None:
    """The mass flow and the target normal velocity reach the inlet."""
    objects = await study.call_tool("rocky_list_processes")
    inlet_id = next(
        entry["id"] for entry in objects.data["registered_objects"] if entry["category"] == "inlet"
    )
    result = await study.call_tool(
        "rocky_set_inlet_properties",
        {
            "inlet_id": inlet_id,
            "mass_flow_rate": 10.0,
            "unit": "kg/s",
            "target_normal_velocity": 1.0,
            "use_target_normal_velocity": True,
            "stop_time": 10.0,
        },
    )
    assert result.data["applied"]["mass_flow_rate"] == pytest.approx(10.0)
    assert result.data["applied"]["use_target_normal_velocity"] is True


async def test_conveyor_is_created(study: Client) -> None:
    """A receiving conveyor is created with its belt speed."""
    result = await study.call_tool(
        "rocky_create_conveyor",
        {"kind": "receiving", "name": "My Belt", "belt_speed": 2.0, "belt_width": 1.5},
    )
    assert result.data["conveyor_id"] == "conveyor_1"
    assert result.data["kind"] == "receiving"


async def test_domain_periodicity_is_applied(study: Client) -> None:
    """The periodic directions and the geometry limit flag reach the domain."""
    result = await study.call_tool(
        "rocky_set_domain",
        {
            "min_values": [0.0, -5.0, -3.0],
            "max_values": [10.0, 2.0, 3.0],
            "periodic_directions": "X",
            "periodic_at_geometry_limits": True,
        },
    )
    assert result.data["cartesian_periodic_directions"] == "X"
    assert result.data["periodic_at_geometry_limits"] is True
    assert result.data["min_m"] == pytest.approx([0.0, -5.0, -3.0])


async def test_solver_extras_are_applied(study: Client) -> None:
    """The simulation target and the compressed file flag reach the solver."""
    result = await study.call_tool(
        "rocky_set_simulation_settings",
        {"compressed_files": True, "processors": 2},
    )
    assert result.data["compressed_files"] is True
    assert result.data["processors"] == 2


async def test_study_info_is_stored(study: Client) -> None:
    """The name, description and customer reach the study."""
    result = await study.call_tool(
        "rocky_set_study_info",
        {"name": "My Simulation", "description": "My DEM Simulation", "customer_name": "ACME"},
    )
    assert result.data["name"] == "My Simulation"
    assert result.data["description"] == "My DEM Simulation"
    assert result.data["customer_name"] == "ACME"


async def test_time_set_is_reported(study: Client) -> None:
    """The computed time set is returned as a list of times."""
    await study.call_tool("rocky_run_simulation", {"non_blocking": False})
    result = await study.call_tool("rocky_get_time_set")
    assert result.data["number_of_time_steps"] == 21
    assert result.data["start_s"] == pytest.approx(0.0)
    assert result.data["end_s"] == pytest.approx(2.0)


async def test_particle_data_is_exported(study: Client, tmp_path) -> None:
    """Per-particle data is written to a CSV file."""
    await study.call_tool("rocky_run_simulation", {"non_blocking": False})
    target = tmp_path / "particle-data.csv"
    result = await study.call_tool(
        "rocky_export_particle_data",
        {"path": str(target), "properties": ["Velocity : Translational : Absolute"]},
    )
    assert result.data["exists"] is True
    assert target.exists()
    content = target.read_text(encoding="utf-8")
    assert "Velocity : Translational : Absolute" in content.splitlines()[0]


async def test_particle_data_requires_results(study: Client, tmp_path) -> None:
    """Exporting particle data before a run reports the missing step."""
    with pytest.raises(ToolError, match="rocky_run_simulation"):
        await study.call_tool("rocky_export_particle_data", {"path": str(tmp_path / "data.csv")})


async def test_particle_data_rejects_unknown_properties(study: Client, tmp_path) -> None:
    """An unknown grid function is reported with the available names."""
    await study.call_tool("rocky_run_simulation", {"non_blocking": False})
    with pytest.raises(ToolError, match="Unknown grid function"):
        await study.call_tool(
            "rocky_export_particle_data",
            {"path": str(tmp_path / "data.csv"), "properties": ["Not A Field"]},
        )
