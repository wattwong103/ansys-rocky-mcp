"""Post-processing and results tools for the Rocky MCP server."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import (
    curve_names,
    envelope,
    get_context,
    get_session,
    record_command,
    require_study,
    require_user_process_collection,
    time_set_values,
    to_float_list,
)
from ansys_rocky_mcp.toolsets import SET_POST_PROCESSING, SET_SCRIPTING

__all__ = ["register"]

_LENGTH_TO_M = {"m": 1.0, "cm": 0.01, "mm": 0.001, "km": 1000.0}


def _three_meters(label: str, values: list[float] | None, unit: str) -> list[float] | None:
    """Return three lengths in meters, or None when the vector is omitted."""
    if values is None:
        return None
    try:
        items = list(values)
    except TypeError as exc:
        raise ToolError(f"{label} requires three numbers.") from exc
    if len(items) != 3:
        raise ToolError(f"{label} requires three numbers, got {len(items)}.")
    try:
        numbers = [float(item) for item in items]
    except (TypeError, ValueError) as exc:
        raise ToolError(f"{label} requires three numbers.") from exc
    try:
        factor = _LENGTH_TO_M[unit]
    except KeyError as exc:
        raise ToolError(
            f"Unsupported length unit {unit!r}. Expected one of {sorted(_LENGTH_TO_M)}."
        ) from exc
    return [number * factor for number in numbers]


def _curve(source: Any, name: str, unit: str | None) -> tuple[list[float], list[float]]:
    """Read a curve from a particles or selection object."""
    getter = getattr(source, "GetNumpyCurve", None)
    if getter is None:
        getter = getattr(source, "GetCurve", None)
    if getter is None:
        raise ToolError(f"{type(source).__name__} exposes neither GetNumpyCurve nor GetCurve.")
    try:
        if unit is None:
            times, values = getter(name)
        else:
            times, values = getter(name, unit=unit)
    except TypeError:
        times, values = getter(name)
    except Exception as exc:
        raise ToolError(f"Could not read the curve {name!r}: {exc}") from exc
    return to_float_list(times), to_float_list(values)


async def rocky_get_curve(
    ctx: Context,
    name: str,
    unit: str | None = None,
    selection_id: str | None = None,
) -> dict[str, Any]:
    """Read a time series produced by the simulation.

    Parameters
    ----------
    name : str
        Curve name, for example ``"Particles Count"`` or
        ``"Particles Mass Flow In"``.
    unit : str | None, default: None
        Unit of the curve values. When omitted, the Rocky default is used.
    selection_id : str | None, default: None
        Identifier of a selection process. When given, the curve is read for
        that selection instead of the whole domain.

    """
    session = get_session(ctx)
    study = require_study(session)

    if selection_id:
        try:
            source = session.registry.resolve(selection_id, "selection")
        except KeyError as exc:
            raise ToolError(str(exc)) from exc
    else:
        source = study.GetParticles()

    times, values = _curve(source, name, unit)
    return envelope(
        session,
        name=name,
        unit=unit,
        selection_id=selection_id,
        number_of_points=len(values),
        times=times,
        values=values,
    )


async def rocky_list_curves(
    ctx: Context,
    selection_id: str | None = None,
) -> dict[str, Any]:
    """List the curve names available on the particles or a selection.

    Parameters
    ----------
    selection_id : str | None, default: None
        Selection to list. When omitted, lists the domain curves.

    """
    session = get_session(ctx)
    study = require_study(session)
    if selection_id:
        try:
            session.registry.resolve(selection_id, "selection")
        except KeyError as exc:
            raise ToolError(str(exc)) from exc
    try:
        properties = dict(study.GetSolver().GetAvailableStandardOutputProperties() or {})
    except Exception as exc:
        raise ToolError(f"Could not list the curves: {exc}") from exc
    return envelope(session, curves=curve_names(properties), selection_id=selection_id)


async def rocky_save_curve(
    ctx: Context,
    name: str,
    path: str,
    unit: str | None = None,
    selection_id: str | None = None,
) -> dict[str, Any]:
    """Write a simulation curve to a CSV file.

    Parameters
    ----------
    name : str
        Curve name, for example ``"Particles Count"``.
    path : str
        Destination CSV path.
    unit : str | None, default: None
        Unit of the curve values.
    selection_id : str | None, default: None
        Selection to read instead of the whole domain.

    """
    session = get_session(ctx)
    study = require_study(session)
    if selection_id:
        try:
            source = session.registry.resolve(selection_id, "selection")
        except KeyError as exc:
            raise ToolError(str(exc)) from exc
    else:
        source = study.GetParticles()
    times, values = _curve(source, name, unit)
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines = ["time_s,value"]
    lines.extend(f"{time},{value}" for time, value in zip(times, values, strict=True))
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return envelope(
        session,
        message=f"Saved {name} to {destination}.",
        path=str(destination),
        name=name,
        number_of_points=len(values),
    )


async def rocky_list_grid_functions(ctx: Context) -> dict[str, Any]:
    """List the grid functions available for the current study."""
    session = get_session(ctx)
    study = require_study(session)
    particles = study.GetParticles()
    try:
        names = list(particles.GetGridFunctionNames())
    except Exception as exc:
        raise ToolError(f"Could not list the grid functions: {exc}") from exc
    return envelope(session, grid_functions=names)


async def rocky_get_grid_function_stats(
    ctx: Context,
    name: str,
    unit: str | None = None,
) -> dict[str, Any]:
    """Read the minimum and maximum of a grid function over the time set.

    Parameters
    ----------
    name : str
        Grid function name, for example
        ``"Velocity : Translational : Absolute"``.
    unit : str | None, default: None
        Unit of the reported values.

    """
    session = get_session(ctx)
    study = require_study(session)
    particles = study.GetParticles()
    try:
        grid_function = particles.GetGridFunction(name)
    except Exception as exc:
        raise ToolError(f"Could not open the grid function {name!r}: {exc}") from exc

    try:
        times = time_set_values(study)
    except Exception:
        times = []

    series: list[dict[str, Any]] = []
    for index, time in enumerate(times):
        try:
            maximum = grid_function.GetMax(unit=unit, time_step=index)
            minimum = grid_function.GetMin(unit=unit, time_step=index)
        except TypeError:
            maximum = grid_function.GetMax(unit)
            minimum = grid_function.GetMin(unit)
        except Exception as exc:
            raise ToolError(
                f"Could not read the grid function {name!r} at time step {index}: {exc}"
            ) from exc
        series.append(
            {
                "time_step": index,
                "time_s": float(time),
                "max": float(maximum),
                "min": float(minimum),
            }
        )

    maxima = [point["max"] for point in series]
    minima = [point["min"] for point in series]
    return envelope(
        session,
        name=name,
        unit=unit,
        number_of_time_steps=len(series),
        overall_max=max(maxima) if maxima else None,
        overall_min=min(minima) if minima else None,
        series=series,
    )


async def rocky_create_selection(
    ctx: Context,
    kind: str = "cylinder",
    size: list[float] | None = None,
    center: list[float] | None = None,
    final_angle: float | None = None,
    unit: str = "m",
    name: str | None = None,
) -> dict[str, Any]:
    """Create a selection process for post-processing.

    Parameters
    ----------
    kind : str, default: "cylinder"
        Either ``"cylinder"`` or ``"cube"``.
    size : list[float] | None, default: None
        Size of the selection as ``[x, y, z]``.
    center : list[float] | None, default: None
        Center of the selection as ``[x, y, z]``.
    final_angle : float | None, default: None
        Final angle of a cylinder selection in degrees.
    unit : str, default: "m"
        Unit of the size and the center.
    name : str | None, default: None
        Name for the created selection.

    """
    session = get_session(ctx)
    study = require_study(session)
    kind = kind.strip().lower()
    if kind not in ("cylinder", "cube"):
        raise ToolError(f"Unknown selection kind {kind!r}. Expected 'cylinder' or 'cube'.")

    size_m = _three_meters("size", size, unit)
    center_m = _three_meters("center", center, unit)

    processes = require_user_process_collection(session)
    particles = study.GetParticles()
    try:
        if kind == "cylinder":
            arguments: dict[str, Any] = {"name": name}
            if center_m is not None:
                arguments["center"] = center_m
            if size_m is not None:
                arguments["size"] = size_m
            if final_angle is not None:
                arguments["final_angle"] = final_angle
            selection = processes.CreateCylinderProcess(particles, **arguments)
        else:
            arguments = {"name": name}
            if center_m is not None:
                arguments["center"] = center_m
            if size_m is not None:
                arguments["magnitude"] = size_m
            selection = processes.CreateCubeProcess(particles, **arguments)
    except Exception as exc:
        raise ToolError(f"Could not create the selection: {exc}") from exc

    if final_angle is not None and kind != "cylinder":
        raise ToolError(
            "'final_angle' applies to cylinder selections only. A Rocky cube "
            "selection has no final angle."
        )
    ident = session.registry.add(
        "selection",
        selection,
        label=name or f"{kind.title()} selection",
        meta={"kind": kind},
    )
    return envelope(
        session,
        message=f"Created a {kind} selection.",
        selection_id=ident,
        kind=kind,
        name=getattr(selection, "GetName", lambda: name or "")(),
    )


async def rocky_export_stl(
    ctx: Context,
    path: str,
    wall_ids: list[str],
    output_unit: str = "m",
) -> dict[str, Any]:
    """Export walls to an STL file through Rocky's export toolkit.

    Parameters
    ----------
    path : str
        Destination STL path.
    wall_ids : list[str]
        Wall identifiers to export, for example ``["wall_1"]``.
    output_unit : str, default: "m"
        Unit written into the file.

    """
    session = get_session(ctx)
    study = require_study(session)
    if not wall_ids:
        raise ToolError("At least one wall id is required.")
    walls = [_resolve_wall(session, wall_id) for wall_id in wall_ids]
    try:
        study.GetExportToolkit().ExportToSTL(
            path,
            walls,
            output_unit=output_unit,
        )
    except Exception as exc:
        raise ToolError(f"Could not export the STL: {exc}") from exc
    return envelope(
        session,
        message=f"Exported {len(walls)} wall(s) to {path}.",
        path=path,
        wall_ids=wall_ids,
        output_unit=output_unit,
    )


def _resolve_wall(session: Any, wall_id: str) -> Any:
    """Resolve a wall id."""
    try:
        return session.registry.resolve(wall_id, "wall")
    except KeyError as exc:
        raise ToolError(str(exc)) from exc


async def rocky_list_processes(ctx: Context) -> dict[str, Any]:
    """List the user processes and registered objects of the study."""
    session = get_session(ctx)
    require_study(session)
    processes = require_user_process_collection(session)
    try:
        names = list(processes.GetProcessNames())
    except Exception:
        names = []
    return envelope(
        session,
        processes=names,
        registered_objects=session.registry.list(),
    )


async def rocky_run_python(ctx: Context, code: str, timeout: int = 60) -> str:
    """Run Python against the connected Rocky application and open study.

    ``app`` and ``study`` in the snippet are the same objects the other tools
    use. ``study`` is ``None`` until a project is open. Variables survive from
    one call to the next. This runs in the server process so the live objects
    stay reachable. A separate interpreter cannot hold them.

    Parameters
    ----------
    code : str
        Python source to execute.
    timeout : int, default: 60
        Maximum number of seconds to wait for the code to finish.

    """
    import asyncio
    import contextlib
    import io
    import traceback

    session = get_session(ctx)
    if not session.config.python_session:
        raise ToolError(
            "The Python session is disabled. Restart the server without "
            "'--no-python-session' to enable it."
        )
    namespace = session.python_namespace()

    def _run() -> str:
        buffer = io.StringIO()
        try:
            with contextlib.redirect_stdout(buffer):
                exec(code, namespace, namespace)  # noqa: S102
        except Exception:
            traceback.print_exc(file=buffer)
        return buffer.getvalue()

    try:
        return await asyncio.wait_for(asyncio.to_thread(_run), timeout=timeout)
    except TimeoutError as exc:
        raise ToolError(f"The Python snippet exceeded {timeout} seconds.") from exc


async def rocky_get_time_set(ctx: Context) -> dict[str, Any]:
    """Return the computed time set of the study in seconds."""
    session = get_session(ctx)
    study = require_study(session)
    times = time_set_values(study)
    return envelope(
        session,
        number_of_time_steps=len(times),
        time_set_s=times,
        start_s=times[0] if times else None,
        end_s=times[-1] if times else None,
    )


async def rocky_get_command_history(ctx: Context, format: str = "list") -> str:
    """Return the commands executed in this session.

    Parameters
    ----------
    format : str, default: "list"
        Output format: ``"list"``, ``"numbered"`` or ``"json"``.

    """
    import json as _json

    context = get_context(ctx)
    history = list(getattr(context, "command_history", []) or [])
    if not history:
        return "No commands executed yet."

    if format == "numbered":
        return "\n".join(f"{index + 1}. {command}" for index, command in enumerate(history))
    if format == "json":
        return _json.dumps(history, indent=2)
    return "\n".join(history)


async def rocky_custom_plot(ctx: Context, plot_code: str, timeout: int = 60) -> Any:
    """Render a custom Matplotlib plot from Python code.

    Use this for charts the dedicated tools do not produce, for example a
    particle count history with annotations. The code runs in the persistent
    Python session, where ``matplotlib.pyplot`` and the helper
    ``save_matplotlib_plot()`` are available. Call ``save_matplotlib_plot()``
    at the end of the code and do not call ``plt.show()``.

    Parameters
    ----------
    plot_code : str
        Python code that creates the figure.
    timeout : int, default: 60
        Maximum number of seconds to wait for the plot.

    """
    from ansys_rocky_mcp._foundation import create_custom_plot

    context = get_context(ctx)
    if getattr(context, "python_session", None) is None:
        raise ToolError(
            "The persistent Python session is disabled. Restart the server without "
            "'--no-python-session' to enable plotting."
        )

    import importlib.util

    if importlib.util.find_spec("matplotlib") is None:
        raise ToolError(
            "Matplotlib is not installed, so 'rocky_custom_plot' cannot run. "
            "Install it with 'pip install ansys-rocky-mcp[plot]'."
        )

    return create_custom_plot(ctx, plot_code, timeout=timeout)


async def rocky_create_cube_process(
    ctx: Context,
    source_id: str | None = None,
    name: str | None = None,
    size: list[float] | None = None,
    center: list[float] | None = None,
    unit: str = "m",
) -> dict[str, Any]:
    """Create a cube selection process.

    A selection restricts the results to a region of the domain, the way the
    cylinder selection does.

    Parameters
    ----------
    source_id : str | None, default: None
        Identifier of the process the selection reads from. Defaults to the
        particles of the study.
    name : str | None, default: None
        Name of the selection.
    size : list[float] | None, default: None
        Size of the cube as ``[x, y, z]``.
    center : list[float] | None, default: None
        Center of the cube as ``[x, y, z]``.
    unit : str, default: "m"
        Unit of the size and the center.

    """
    session = get_session(ctx)
    study = require_study(session)
    processes = require_user_process_collection(session)

    parent = study.GetParticles()
    if source_id is not None:
        try:
            parent = session.registry.resolve(source_id)
        except KeyError as exc:
            raise ToolError(str(exc)) from exc

    try:
        selection = processes.CreateCubeProcess(parent, name=name)
    except Exception as exc:
        raise ToolError(f"Could not create the cube selection: {exc}") from exc

    try:
        if size is not None:
            values = list(size)
            while len(values) < 3:
                values.append(values[-1])
            selection.SetSize(values[0], values[1], values[2], unit=unit)
        if center is not None:
            values = list(center)
            while len(values) < 3:
                values.append(values[-1])
            selection.SetCenter(values[0], values[1], values[2], unit=unit)
    except Exception as exc:
        raise ToolError(f"Could not size the cube selection: {exc}") from exc

    ident = session.registry.add(
        "selection",
        selection,
        label=name or "Cube selection",
        meta={"kind": "cube"},
    )
    record_command(ctx, "CREATE CUBE SELECTION")
    return envelope(
        session,
        message="Created a cube selection.",
        selection_id=ident,
        kind="cube",
        name=getattr(selection, "GetName", lambda: name or "")(),
    )


async def rocky_create_property_process(
    ctx: Context,
    grid_function: str,
    source_id: str | None = None,
    name: str | None = None,
    filter_type: str = "Range",
    min_value: float | None = None,
    max_value: float | None = None,
    cut_value: float | None = None,
) -> dict[str, Any]:
    """Create a property (filter) process on a grid function.

    A property process keeps the elements whose grid function value falls in
    a range, or whose value equals a single cut value. The official Rocky
    mixing script builds its per-group analysis on top of one.

    Parameters
    ----------
    grid_function : str
        Name of the grid function to filter on, for example ``"Particle Group"``.
    source_id : str | None, default: None
        Identifier of the process the filter reads from. Defaults to the
        particles of the study.
    name : str | None, default: None
        Name of the process.
    filter_type : str, default: "Range"
        Either ``"Range"`` (filter between the min and max value) or
        ``"Value"`` (filter on a single cut value).
    min_value : float | None, default: None
        Lower bound of the range.
    max_value : float | None, default: None
        Upper bound of the range.
    cut_value : float | None, default: None
        The single value to keep, for a ``"Value"`` filter.

    """
    session = get_session(ctx)
    study = require_study(session)
    processes = require_user_process_collection(session)

    filter_type = filter_type.strip().capitalize()
    if filter_type not in ("Range", "Value"):
        raise ToolError(f"Unknown filter type {filter_type!r}. Expected 'Range' or 'Value'.")

    parent = study.GetParticles()
    if source_id is not None:
        try:
            parent = session.registry.resolve(source_id)
        except KeyError as exc:
            raise ToolError(str(exc)) from exc

    try:
        process = processes.CreatePropertyProcess(parent, name=name)
    except Exception as exc:
        raise ToolError(f"Could not create the property process: {exc}") from exc

    try:
        process.SetPropertyGridFunction(grid_function)
        process.SetType(filter_type)
        if min_value is not None:
            process.SetMinValue(min_value)
        if max_value is not None:
            process.SetMaxValue(max_value)
        if cut_value is not None:
            process.SetCutValue(cut_value)
    except Exception as exc:
        raise ToolError(f"Could not configure the property process: {exc}") from exc

    ident = session.registry.add(
        "selection",
        process,
        label=name or f"Property filter on {grid_function}",
        meta={"kind": "property", "grid_function": grid_function},
    )
    record_command(ctx, f"CREATE PROPERTY PROCESS {grid_function}")
    return envelope(
        session,
        message=f"Created a property process on {grid_function!r}.",
        selection_id=ident,
        grid_function=grid_function,
        filter_type=filter_type,
        name=getattr(process, "GetName", lambda: name or "")(),
    )


async def rocky_create_eulerian_statistics(
    ctx: Context,
    source_id: str | None = None,
    divisions: list[int] | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    """Create an Eulerian statistics process.

    Eulerian statistics bin the particles of the parent process into a
    regular grid and report the particle quantities per cell. This is the
    Rocky-native way to analyse a region cell by cell, and it is what the
    official Rocky mixing script builds on.

    Parameters
    ----------
    source_id : str | None, default: None
        Identifier of the process the statistics read from. Defaults to the
        particles of the study.
    divisions : list[int] | None, default: None
        Number of divisions along X, Y and Z.
    name : str | None, default: None
        Name of the process.

    """
    session = get_session(ctx)
    study = require_study(session)
    processes = require_user_process_collection(session)

    parent = study.GetParticles()
    if source_id is not None:
        try:
            parent = session.registry.resolve(source_id)
        except KeyError as exc:
            raise ToolError(str(exc)) from exc

    try:
        process = processes.CreateEulerianStatistics(parent, name=name)
    except Exception as exc:
        raise ToolError(f"Could not create the Eulerian statistics process: {exc}") from exc

    if divisions is not None:
        if len(divisions) != 3:
            raise ToolError(f"divisions must have three values (x, y, z), got {len(divisions)}.")
        try:
            process.SetDivisions(tuple(int(value) for value in divisions))
        except Exception as exc:
            raise ToolError(f"Could not set the divisions: {exc}") from exc

    ident = session.registry.add(
        "selection",
        process,
        label=name or "Eulerian statistics",
        meta={"kind": "eulerian_statistics"},
    )
    record_command(ctx, "CREATE EULERIAN STATISTICS")
    return envelope(
        session,
        message="Created an Eulerian statistics process.",
        selection_id=ident,
        divisions=list(process.GetDivisions()) if hasattr(process, "GetDivisions") else None,
        available_operations=(
            list(process.GetAvailableOperations())
            if hasattr(process, "GetAvailableOperations")
            else []
        ),
        name=getattr(process, "GetName", lambda: name or "")(),
    )


def register(mcp: Any) -> None:
    """Register the results tools on the MCP server."""
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_get_curve)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_list_curves)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_save_curve)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_list_grid_functions)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_get_grid_function_stats)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_create_selection)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_create_cube_process)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_create_property_process)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_create_eulerian_statistics)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_list_processes)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_get_time_set)
    mcp.tool(tags={SET_POST_PROCESSING})(rocky_export_stl)
    mcp.tool(tags={SET_SCRIPTING})(rocky_run_python)
    mcp.tool(tags={SET_SCRIPTING})(rocky_custom_plot)
    mcp.tool(tags={SET_SCRIPTING})(rocky_get_command_history)
