"""Geometry analysis tools for the Rocky MCP server.

Rocky exposes grid functions on the *geometries* (the imported walls) as
well as on the particles. The official Ansys boundary export script reads
them, and they are what a loads or a stress analysis needs.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import (
    envelope,
    get_session,
    record_command,
    require_study,
    time_set_values,
)
from ansys_rocky_mcp.toolsets import SET_POST_PROCESSING

__all__ = ["register"]


def _geometry_collection(study: Any) -> Any:
    """Return the geometry collection of a study."""
    try:
        return study.GetGeometryCollection()
    except Exception as exc:
        raise ToolError(f"Could not read the geometry collection: {exc}") from exc


async def rocky_list_geometries(ctx: Context) -> dict[str, Any]:
    """List the geometries (imported walls) of the study.

    Returns the names of the geometries and the bounding box that contains
    them, which is what the official Rocky mixing script uses to size its
    analysis region.
    """
    session = get_session(ctx)
    study = require_study(session)
    collection = _geometry_collection(study)

    try:
        names = list(collection.GetGeometryNames())
    except Exception as exc:
        raise ToolError(f"Could not list the geometries: {exc}") from exc

    bounding_box = None
    try:
        box = collection.GetBoundingBox()
        bounding_box = [[float(value) for value in row] for row in box]
    except Exception:
        bounding_box = None

    return envelope(
        session,
        geometries=names,
        number_of_geometries=len(names),
        bounding_box=bounding_box,
    )


async def rocky_get_geometry_grid_functions(
    ctx: Context, geometry: str | None = None
) -> dict[str, Any]:
    """List the grid functions available on a geometry.

    Geometry grid functions are either *nodal* (one value per node) or
    *cell* (one value per triangle), which is what the official Rocky
    boundary export script distinguishes.

    Parameters
    ----------
    geometry : str | None, default: None
        Name of the geometry. When omitted, the grid functions of every
        geometry are returned.

    """
    session = get_session(ctx)
    study = require_study(session)
    collection = _geometry_collection(study)

    try:
        names = list(collection.GetGeometryNames())
    except Exception as exc:
        raise ToolError(f"Could not list the geometries: {exc}") from exc

    targets = [geometry] if geometry is not None else names
    unknown = [name for name in targets if name not in names]
    if unknown:
        raise ToolError(
            f"Unknown geometry {unknown[0]!r}. Available geometries: {', '.join(names)}."
        )

    result: dict[str, Any] = {}
    for name in targets:
        try:
            target = collection.GetGeometry(name)
            functions = []
            for function_name in target.GetGridFunctionNames():
                location = None
                try:
                    location = target.GetGridFunction(function_name).GetLocation()
                except Exception:
                    location = None
                functions.append({"name": function_name, "location": location})
            result[name] = functions
        except Exception as exc:
            raise ToolError(f"Could not read the grid functions of {name!r}: {exc}") from exc

    return envelope(session, grid_functions=result)


async def rocky_export_geometry_data(
    ctx: Context,
    geometry: str,
    path: str,
    grid_functions: list[str] | None = None,
    time_step: int | None = None,
) -> dict[str, Any]:
    """Export the grid function values of a geometry to a CSV file.

    This is the per-node and per-cell data of a wall, which is what the
    official Rocky boundary export script writes.

    Parameters
    ----------
    geometry : str
        Name of the geometry to export.
    path : str
        Destination CSV file.
    grid_functions : list[str] | None, default: None
        Grid functions to export. When omitted, every grid function of the
        geometry is exported.
    time_step : int | None, default: None
        Index of the time step to export. When omitted, the current time step
        is used.

    """
    session = get_session(ctx)
    study = require_study(session)
    collection = _geometry_collection(study)

    try:
        target = collection.GetGeometry(geometry)
    except Exception as exc:
        raise ToolError(f"Could not read the geometry {geometry!r}: {exc}") from exc

    try:
        available = list(target.GetGridFunctionNames())
    except Exception as exc:
        raise ToolError(f"Could not list the grid functions: {exc}") from exc

    selected = list(grid_functions) if grid_functions else available
    unknown = [name for name in selected if name not in available]
    if unknown:
        raise ToolError(f"Unknown grid function(s) {unknown}. Available: {', '.join(available)}.")
    if not selected:
        raise ToolError("There are no grid functions to export.")

    times = time_set_values(study)
    step = len(times) - 1 if time_step is None else int(time_step)
    if step < 0 or (times and step >= len(times)):
        raise ToolError(f"Invalid time step {step}. The time set has {len(times)} steps.")

    destination = Path(path).expanduser()
    if destination.parent and str(destination.parent) not in ("", "."):
        destination.parent.mkdir(parents=True, exist_ok=True)

    rows = 0
    try:
        with destination.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["time_s", *selected])
            writer.writerow([times[step] if times else 0.0])
            for name in selected:
                array = target.GetGridFunction(name).GetArray(time_step=step)
                for value in _flatten(array):
                    writer.writerow([value])
                    rows += 1
    except Exception as exc:
        raise ToolError(f"Could not export the geometry data to {destination}: {exc}") from exc

    record_command(ctx, f"EXPORT GEOMETRY DATA {geometry} {destination}")
    return envelope(
        session,
        message=f"Exported the geometry data of {geometry!r} to {destination}.",
        geometry=geometry,
        path=str(destination),
        grid_functions=selected,
        time_step=step,
        number_of_rows=rows,
        exists=destination.exists(),
    )


def _flatten(array: Any) -> list[Any]:
    """Flatten a grid function array into a list of scalar values."""
    if array is None:
        return []
    values: list[Any] = []
    for row in array:
        if hasattr(row, "__len__") and not isinstance(row, str):
            values.extend(float(value) for value in row)
        else:
            values.append(float(row))
    return values


def register(mcp: Any) -> None:
    """Register the geometry tools on the MCP server."""
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_list_geometries)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_get_geometry_grid_functions)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_export_geometry_data)
