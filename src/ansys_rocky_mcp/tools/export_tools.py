"""Export and discovery tools for the Rocky MCP server."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import (
    curve_names,
    envelope,
    get_session,
    record_command,
    require_study,
    time_set_values,
)
from ansys_rocky_mcp.toolsets import SET_POST_PROCESSING

__all__ = ["register"]

#: Export kinds understood by :func:`rocky_export_results`.
EXPORT_KINDS = (
    "particles_stl",
    "geometry_stl",
    "geometry_loads",
    "fem_forces",
)


async def rocky_list_output_properties(ctx: Context) -> dict[str, Any]:
    """List the curves and output properties the solver can report.

    Use this before ``rocky_get_curve`` so that curve names are discovered
    rather than guessed.
    """
    session = get_session(ctx)
    study = require_study(session)
    solver = study.GetSolver()

    properties: dict[str, Any] = {}
    getter = getattr(solver, "GetAvailableStandardOutputProperties", None)
    if getter is not None:
        try:
            properties = dict(getter() or {})
        except Exception:
            properties = {}

    grid_functions: list[str] = []
    try:
        grid_functions = list(study.GetParticles().GetGridFunctionNames())
    except Exception:
        grid_functions = []

    names = curve_names(properties)
    return envelope(
        session,
        output_properties=names,
        curve_names=names,
        grid_functions=grid_functions,
    )


def _resolve_entities(session: Any, entities: list[str]) -> list[Any]:
    """Turn registry ids or plain names into Rocky entities."""
    resolved: list[Any] = []
    for entity in entities:
        try:
            resolved.append(session.registry.resolve(entity))
        except KeyError:
            # Not a registered object; pass the name through, the Rocky API
            # accepts element names as well as objects.
            resolved.append(entity)
    return resolved


async def rocky_export_results(
    ctx: Context,
    kind: str,
    path: str,
    entities: list[str] | None = None,
    time_step: int | None = None,
    output_unit: str | None = None,
) -> dict[str, Any]:
    """Export simulation results to a file.

    Parameters
    ----------
    kind : str
        What to export.

        * ``"particles_stl"`` - the shape of one particle definition as STL.
        * ``"geometry_stl"`` - the study geometry as STL.
        * ``"geometry_loads"`` - the loads acting on the geometry, as CSV.
        * ``"fem_forces"`` - FEM forces, as CSV.
    path : str
        Destination file. The extension should match the kind (``.stl`` or
        ````.csv``).
    entities : list[str] | None, default: None
        Identifiers of the study elements to export. Registry identifiers
        such as ``"wall_1"`` and plain element names are both accepted.
        Required for every kind except ``"particles_stl"``.
    time_step : int | None, default: None
        Time step to export. When omitted, the current time step is used.
    output_unit : str | None, default: None
        Unit for the exported geometry.

    """
    session = get_session(ctx)
    study = require_study(session)
    kind = kind.strip().lower()
    if kind not in EXPORT_KINDS:
        raise ToolError(f"Unknown export kind {kind!r}. Expected one of {EXPORT_KINDS}.")

    target = Path(path).expanduser()
    if kind == "particles_stl" and not entities:
        raise ToolError(
            "'particles_stl' needs the particle to export. Pass the particle "
            "identifier in 'entities'."
        )
    if kind != "particles_stl" and not entities:
        raise ToolError(f"'{kind}' needs at least one entity in 'entities'.")

    try:
        toolkit = study.GetExportToolkit()
    except Exception as exc:
        raise ToolError(f"Could not open the Rocky export toolkit: {exc}") from exc

    resolved = _resolve_entities(session, list(entities or []))

    try:
        if kind == "particles_stl":
            toolkit.ExportParticleToStl(
                str(target),
                resolved[0],
                time_to_export=time_step,
                output_unit=output_unit,
            )
        elif kind == "geometry_stl":
            toolkit.ExportToSTL(
                str(target),
                resolved,
                time_to_export=time_step,
                output_unit=output_unit,
            )
        elif kind == "geometry_loads":
            toolkit.ExportGeometryLoads(str(target), resolved, timestep_to_export=time_step)
        else:
            toolkit.ExportFEMForces(str(target), resolved, timestep_to_export=time_step)
    except Exception as exc:
        raise ToolError(f"Could not export the results to {target}: {exc}") from exc

    record_command(ctx, f"EXPORT {kind} {target}")
    return envelope(
        session,
        message=f"Exported {kind} to {target}.",
        kind=kind,
        path=str(target),
        entities=list(entities or []),
        time_step=time_step,
        exists=target.exists(),
    )


async def rocky_export_particle_data(
    ctx: Context,
    path: str,
    properties: list[str] | None = None,
    time_start: int | None = None,
    time_stop: int | None = None,
) -> dict[str, Any]:
    """Export per-particle data to a CSV file.

    This writes the requested grid function values for every particle at
    every time step of the selected range, which is how the official Rocky
    export scripts produce particle data.

    Parameters
    ----------
    path : str
        Destination CSV file.
    properties : list[str] | None, default: None
        Grid functions to export. When omitted, every available grid function
        is exported.
    time_start : int | None, default: None
        Index of the first time step. Defaults to the first one.
    time_stop : int | None, default: None
        Index of the last time step. Defaults to the last one.

    """
    import csv

    session = get_session(ctx)
    study = require_study(session)

    if not study.HasResults():
        raise ToolError(
            "There are no results in this project. Run 'rocky_run_simulation' before "
            "exporting particle data."
        )

    particles = study.GetParticles()
    try:
        available = list(particles.GetGridFunctionNames())
    except Exception as exc:
        raise ToolError(f"Could not list the grid functions: {exc}") from exc

    selected = list(properties) if properties else available
    unknown = [name for name in selected if name not in available]
    if unknown:
        raise ToolError(f"Unknown grid function(s) {unknown}. Available: {', '.join(available)}.")
    if not selected:
        raise ToolError("There are no grid functions to export.")

    times = time_set_values(study)
    first = 0 if time_start is None else int(time_start)
    last = len(times) - 1 if time_stop is None else int(time_stop)
    if first < 0 or last < 0 or first > last or last >= len(times):
        raise ToolError(f"Invalid time range {first}..{last}. The time set has {len(times)} steps.")

    target = Path(path).expanduser()
    if target.parent and str(target.parent) not in ("", "."):
        target.parent.mkdir(parents=True, exist_ok=True)

    rows = 0
    try:
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["time_s", *selected])
            for index in range(first, last + 1):
                writer.writerow([times[index]])
                # Read each grid function once per time step, not once per
                # particle: the array holds every particle of the step.
                arrays = []
                for name in selected:
                    try:
                        arrays.append(particles.GetGridFunction(name).GetArray(time_step=index))
                    except Exception:
                        arrays.append(None)
                for particle_index in range(int(particles.GetNumberOfParticles(index))):
                    values = [_particle_value(array, particle_index) for array in arrays]
                    writer.writerow(values)
                    rows += 1
    except Exception as exc:
        raise ToolError(f"Could not export the particle data to {target}: {exc}") from exc

    record_command(ctx, f"EXPORT PARTICLE DATA {target}")
    return envelope(
        session,
        message=f"Exported particle data to {target}.",
        path=str(target),
        properties=selected,
        time_start=first,
        time_stop=last,
        number_of_particle_rows=rows,
        exists=target.exists(),
    )


def _particle_value(array: Any, index: int) -> Any:
    """Return one particle value from a grid function array."""
    if array is None:
        return ""
    try:
        value = array[index]
    except Exception:
        return ""
    if hasattr(value, "__len__") and not isinstance(value, str):
        return ";".join(f"{float(component):.6e}" for component in value)
    try:
        return f"{float(value):.6e}"
    except (TypeError, ValueError):
        return str(value)


def register(mcp: Any) -> None:
    """Register the export tools on the MCP server."""
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_list_output_properties)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_export_results)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_export_particle_data)
