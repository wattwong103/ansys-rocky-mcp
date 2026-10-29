"""Export and discovery tools for the Rocky MCP server."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import envelope, get_session, require_study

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

    return envelope(
        session,
        output_properties=properties,
        curve_names=sorted(properties),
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

    return envelope(
        session,
        message=f"Exported {kind} to {target}.",
        kind=kind,
        path=str(target),
        entities=list(entities or []),
        time_step=time_step,
        exists=target.exists(),
    )


def register(mcp: Any) -> None:
    """Register the export tools on the MCP server."""
    mcp.tool()(rocky_list_output_properties)
    mcp.tool()(rocky_export_results)
