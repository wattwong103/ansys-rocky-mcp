"""Shared helpers for the Rocky MCP tools."""

from __future__ import annotations

from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.session import RockySession

__all__ = [
    "envelope",
    "get_session",
    "require_project",
    "require_study",
    "require_user_process_collection",
    "curve_names",
    "to_float_list",
]


def get_session(ctx: Context) -> RockySession:
    """Return the Rocky session carried by the MCP lifespan context.

    Raises
    ------
    ToolError
        When the session has not been initialized.

    """
    lifespan = getattr(ctx.request_context, "lifespan_context", None)
    session = getattr(lifespan, "session", None)
    if session is None:
        raise ToolError(
            "The Rocky session is not initialized. Restart the MCP server; the "
            "session is created during server startup."
        )
    return session


def get_context(ctx: Context) -> Any:
    """Return the application context of the current MCP session.

    FastMCP exposes the lifespan result on the request context; the
    ``fastmcp._lifespan_result`` attribute is the fallback used by the
    official PyAnsys examples.
    """
    context = getattr(ctx.request_context, "lifespan_context", None)
    if context is not None:
        return context
    return getattr(getattr(ctx, "fastmcp", None), "_lifespan_result", None)


def record_command(ctx: Context, command: str) -> None:
    """Record an executed command in the session history.

    The history is exposed through ``rocky_get_command_history`` so the agent
    can review what it has already done.
    """
    context = get_context(ctx)
    if context is None:
        return
    history = getattr(context, "command_history", None)
    if history is not None:
        history.append(command)
    statistics = context.metadata.setdefault("statistics", {})
    statistics["commands_executed"] = statistics.get("commands_executed", 0) + 1


def require_project(session: RockySession) -> Any:
    """Return the open Rocky project.

    Raises
    ------
    ToolError
        When no project is open.

    """
    try:
        return session.get_project()
    except RuntimeError as exc:
        raise ToolError(str(exc)) from exc


def require_study(session: RockySession) -> Any:
    """Return the active Rocky study.

    Raises
    ------
    ToolError
        When no project is open.

    """
    try:
        return session.get_study()
    except RuntimeError as exc:
        raise ToolError(str(exc)) from exc


def require_user_process_collection(session: RockySession) -> Any:
    """Return the user process collection of the open project.

    In the Rocky API the user process collection belongs to the *project*,
    not to the study, so it is always reached through ``project``.

    Raises
    ------
    ToolError
        When no project is open or the project has no process collection.

    """
    project = require_project(session)
    try:
        processes = project.GetUserProcessCollection()
    except Exception as exc:
        raise ToolError(f"Could not read the user process collection: {exc}") from exc
    if processes is None:
        raise ToolError("The open project exposes no user process collection.")
    return processes


def envelope(session: RockySession, **payload: Any) -> dict[str, Any]:
    """Wrap a tool payload with the backend provenance tags.

    Every response carries ``backend`` and ``simulated`` so that an AI client
    can never present simulated numbers as real Rocky results.
    """
    return {
        "backend": session.backend.mode if session.backend else session.config.backend,
        "simulated": session.simulated,
        **payload,
    }


def time_set_values(study: Any) -> list[float]:
    """Return the computed time set of a study in seconds.

    The Rocky API returns a ``TimeSet`` object whose values are read with
    ``GetValues()``. Older builds expose the values directly, so both shapes
    are handled.
    """
    try:
        time_set = study.GetTimeSet()
    except Exception:
        return []
    if time_set is None:
        return []

    getter = getattr(time_set, "GetValues", None)
    if getter is not None:
        try:
            return [float(value) for value in getter()]
        except Exception:
            pass
    try:
        return [float(value) for value in time_set]
    except TypeError:
        return []


def to_float_list(values: Any) -> list[float]:
    """Convert an array-like value into a list of floats."""
    if values is None:
        return []
    if hasattr(values, "tolist"):
        values = values.tolist()
    try:
        return [float(value) for value in values]
    except TypeError:
        return [float(values)]


def curve_names(properties: dict[str, Any]) -> list[str]:
    """Return the full curve names from the solver's output properties.

    Rocky reports standard output properties as a mapping of a property name
    to its sub-properties, for example ``{"Particles": ["Count"]}``. The
    curve a tool reads is the concatenation, ``"Particles Count"``. A property
    without sub-properties is already a full curve name.

    Parameters
    ----------
    properties : dict[str, Any]
        The mapping returned by ``GetAvailableStandardOutputProperties``.

    """
    names: list[str] = []
    for name, sub in properties.items():
        if isinstance(sub, (list, tuple)) and sub:
            names.extend(f"{name} {item}" for item in sub)
        else:
            names.append(str(name))
    return sorted(names)
