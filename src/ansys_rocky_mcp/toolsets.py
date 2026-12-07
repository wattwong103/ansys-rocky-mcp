"""Tool sets for the Ansys Rocky MCP server.

Ansys products discover MCP capabilities through *tool sets*: named groups of
tools with a short description and a ``skill`` explaining to the AI agent when
and how to use them. The definitions are published as the
``toolsets://definition`` resource, which is the mechanism several Ansys
products use to present the available capabilities in their user interface.

The ``tools`` list of every set is derived from the tags actually applied to
the registered tools, so a set can never drift away from the tools it claims
to contain.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "SET_POST_PROCESSING",
    "SET_PROJECT",
    "SET_SCRIPTING",
    "SET_SESSION",
    "SET_SETUP",
    "SET_SIMULATION",
    "TOOL_SETS",
    "build_tool_set_definitions",
]

SET_SESSION = "session"
SET_PROJECT = "project"
SET_SETUP = "setup"
SET_SIMULATION = "simulation"
SET_POST_PROCESSING = "post_processing"
SET_SCRIPTING = "scripting"

#: Authored metadata for each tool set. The ``tools`` list is generated.
TOOL_SETS: dict[str, dict[str, str]] = {
    SET_SESSION: {
        "description": (
            "Inspect the state of the Ansys Rocky session and start or stop the "
            "connection to the solver."
        ),
        "skill": (
            "Call rocky_status first: it never launches Rocky and reports the "
            "backend, whether Ansys Rocky is installed, the open project and the "
            "simulation state. Use rocky_connect to launch or attach to Rocky when "
            "the real solver is needed, and rocky_disconnect to release it. Every "
            "response carries 'backend' and 'simulated'; when simulated is true, "
            "say so rather than reporting the numbers as solver output."
        ),
    },
    SET_PROJECT: {
        "description": ("Create, open, save and describe the Rocky project and its study."),
        "skill": (
            "Use rocky_create_project or rocky_open_project to get a project, then "
            "rocky_describe_study to confirm what the study actually contains. "
            "rocky_set_study_info records the name, description and customer. "
            "rocky_save_project persists the project, and rocky_close_project "
            "closes it."
        ),
    },
    SET_SETUP: {
        "description": (
            "Build the DEM study: geometry, boundaries, particles, inlets, "
            "outlets, conveyors, physics, materials and SPH."
        ),
        "skill": (
            "Build the study in this order. 1) Import geometry with "
            "rocky_import_wall and set its properties with rocky_set_wall_"
            "properties. 2) Create the particle with rocky_create_particle, then "
            "give it a real size distribution with rocky_set_size_distribution. "
            "3) Create the inlet and outlet surfaces and attach the particle "
            "with rocky_create_inlet and rocky_create_outlet; rocky_create_"
            "volumetric_inlet fills a box or selected walls instead. 4) Add "
            "conveyors with rocky_create_feed_conveyor or rocky_create_receiving_"
            "conveyor. 5) Set the physics with rocky_set_gravity and "
            "rocky_set_contact_models (or rocky_set_physics), create materials "
            "with rocky_create_material and rocky_create_fluid_material, and "
            "describe how they interact with rocky_set_material_interaction. "
            "6) For SPH, configure rocky_set_sph and rocky_set_sph_boundary. "
            "7) Bound the domain with rocky_set_domain and configure the solver "
            "with rocky_set_simulation_settings. 8) Call rocky_describe_study "
            "and check the result before running. Objects are addressed by the "
            "short identifiers the tools return, such as surface_1 or particle_1."
        ),
    },
    SET_SIMULATION: {
        "description": "Start the Rocky solver and follow the run to completion.",
        "skill": (
            "Call rocky_run_simulation with non_blocking true, then poll "
            "rocky_simulation_status for progress, or rocky_wait_for_completion "
            "to block until the run finishes. rocky_stop_simulation stops a run, "
            "rocky_extend_simulation adds time to it, and rocky_delete_results "
            "clears the results so the next run starts clean. Results only exist "
            "once the simulation has completed."
        ),
    },
    SET_POST_PROCESSING: {
        "description": ("Read curves and grid functions, build selections and export results."),
        "skill": (
            "Call rocky_list_output_properties or rocky_list_curves to discover "
            "the available curve names instead of guessing them, then "
            "rocky_get_curve to read a time series and rocky_save_curve to write "
            "one to disk. Use rocky_list_grid_functions and rocky_get_grid_"
            "function_stats for field data, and rocky_create_selection to "
            "restrict results to a region. rocky_get_time_set lists the computed "
            "time steps. rocky_export_results, rocky_export_particle_data and "
            "rocky_export_stl write the results to disk."
        ),
    },
    SET_SCRIPTING: {
        "description": (
            "Run custom Python against Rocky, plot results and review the session history."
        ),
        "skill": (
            "Use rocky_run_python as an escape hatch for anything the dedicated "
            "tools do not cover; the session keeps state between calls. "
            "rocky_custom_plot renders a Matplotlib figure from Python code. "
            "rocky_get_command_history shows what has been run so far."
        ),
    },
}


def build_tool_set_definitions(tools: Any) -> list[dict[str, Any]]:
    """Group registered tools into the tool set definitions.

    Parameters
    ----------
    tools : Any
        The sequence of tools returned by ``FastMCP.list_tools()``.

    Returns
    -------
    list[dict[str, Any]]
        One definition per tool set, each with ``name``, ``description``,
        ``skill`` and ``tools``.

    """
    grouped: dict[str, list[str]] = {name: [] for name in TOOL_SETS}
    for tool in tools:
        for tag in getattr(tool, "tags", set()) or set():
            if tag in grouped:
                grouped[tag].append(tool.name)

    return [
        {
            "name": name,
            "description": meta["description"],
            "skill": meta["skill"],
            "tools": sorted(grouped[name]),
        }
        for name, meta in TOOL_SETS.items()
    ]
