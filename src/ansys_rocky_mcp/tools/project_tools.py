"""Project-level tools for the Rocky MCP server."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import (
    envelope,
    get_session,
    record_command,
    require_study,
)
from ansys_rocky_mcp.toolsets import SET_PROJECT

__all__ = ["register"]


def _class_name(element: Any) -> str:
    """Return the Rocky class name of an element, or an empty string."""
    getter = getattr(element, "GetClassName", None)
    if getter is None:
        return ""
    try:
        return str(getter())
    except Exception:  # pragma: no cover - remote calls may fail
        return ""


def _safe(call: Any, default: Any = None) -> Any:
    """Call ``call`` and return ``default`` when it fails."""
    try:
        return call()
    except Exception:
        return default


def _describe_element(element: Any) -> dict[str, Any]:
    """Describe a single study element without raising."""
    description: dict[str, Any] = {
        "class": _class_name(element),
        "name": _safe(getattr(element, "GetName", lambda: None)),
    }
    if hasattr(element, "GetMaxRadius"):
        description["max_radius_m"] = _safe(lambda: element.GetMaxRadius("m"))
    if hasattr(element, "GetLength"):
        description["length_m"] = _safe(lambda: element.GetLength("m"))
        description["width_m"] = _safe(lambda: element.GetWidth("m"))
    if hasattr(element, "GetCenter"):
        description["center_m"] = _safe(lambda: list(element.GetCenter("m")))
    if hasattr(element, "GetShape"):
        description["shape"] = _safe(element.GetShape)
    if hasattr(element, "GetMinimumSize"):
        description["sieve_size_m"] = _safe(lambda: element.GetMinimumSize("m"))
    if hasattr(element, "GetInputPropertiesList"):
        properties = _safe(element.GetInputPropertiesList, []) or []
        description["mass_flow_t_h"] = _safe(
            lambda: properties[0].GetMassFlowRate("t/h") if properties else None
        )
    return description


def describe_study(session: Any) -> dict[str, Any]:
    """Return a JSON-serializable snapshot of the open project and study."""
    project = session.get_project()
    study = project.GetStudy()

    element_names = _safe(lambda: study.GetElementNames(), []) or []
    elements: list[dict[str, Any]] = []
    for name in element_names:
        element = _safe(lambda name=name: study.GetElement(name))
        if element is None:
            elements.append({"name": name, "class": ""})
            continue
        elements.append(_describe_element(element))

    domain = _safe(study.GetDomainSettings)
    physics = _safe(study.GetPhysics)
    solver = _safe(study.GetSolver)
    # The user process collection belongs to the project, not to the study.
    processes = _safe(project.GetUserProcessCollection)
    process_names = _safe(lambda: list(processes.GetProcessNames()), []) or [] if processes else []

    summary: dict[str, Any] = {}
    if hasattr(study, "to_dict"):
        summary = study.to_dict()

    return {
        "project": {
            "filename": _safe(project.GetProjectFilename, "") or "",
            "has_unsaved_changes": _safe(project.HasUnsavedChanges, False),
            "studies": _safe(project.GetStudyNames, []) or [],
        },
        "study": {
            "name": _safe(getattr(study, "GetName", lambda: "Study 1")),
            "elements": elements,
            "domain": {
                "min_m": _safe(lambda: list(domain.GetCoordinateLimitsMinValues("m")), []),
                "max_m": _safe(lambda: list(domain.GetCoordinateLimitsMaxValues("m")), []),
                "use_boundary_limits": _safe(domain.GetUseBoundaryLimits),
                "domain_type": _safe(domain.GetDomainType),
                "cartesian_periodic_directions": _safe(domain.GetCartesianPeriodicDirections),
                "cylindrical_periodic_directions": _safe(domain.GetCylindricalPeriodicDirections),
                "number_of_divisions": _safe(domain.GetNumberOfDivisions),
                "periodic_min_m": _safe(
                    lambda: list(domain.GetPeriodicLimitsMinCoordinates("m")), []
                ),
                "periodic_max_m": _safe(
                    lambda: list(domain.GetPeriodicLimitsMaxCoordinates("m")), []
                ),
                "periodic_at_geometry_limits": _safe(domain.GetPeriodicAtGeometryLimits),
            }
            if domain is not None
            else {},
            "gravity_m_s2": [
                _safe(lambda: physics.GetGravityXDirection("m/s2")),
                _safe(lambda: physics.GetGravityYDirection("m/s2")),
                _safe(lambda: physics.GetGravityZDirection("m/s2")),
            ]
            if physics is not None
            else [],
            "contact_models": {
                "normal_force": _safe(physics.GetNormalForceModel) if physics is not None else None,
                "tangential_force": _safe(physics.GetTangentialForceModel)
                if physics is not None
                else None,
                "rolling_resistance": _safe(physics.GetRollingResistanceModel)
                if physics is not None
                else None,
                "adhesion": _safe(physics.GetAdhesionModel) if physics is not None else None,
                "restitution_model": _safe(physics.GetRestitutionModel)
                if physics is not None
                else None,
                "thermal": _safe(physics.GetEnableThermalModel) if physics is not None else None,
            },
            "solver": {
                "duration_s": _safe(lambda: solver.GetSimulationDuration("s")),
                "time_interval_s": _safe(lambda: solver.GetTimeInterval("s")),
                "processors": _safe(solver.GetNumberOfProcessors),
                "execution_mode": _safe(solver.GetExecutionMode),
                "curves_frequency": _safe(solver.GetSolverCurvesFrequency),
                "timestep_model": _safe(solver.GetTimestepModel),
                "fixed_timestep_s": _safe(lambda: solver.GetFixedTimestep("s")),
                "use_fixed_timestep": _safe(solver.GetUseFixedTimestep),
                "processing_unit": _safe(solver.GetProcessingUnit),
                "release_without_overlap_check": _safe(
                    solver.GetReleaseParticlesWithoutOverlapCheck
                ),
                "breakage_delay_s": _safe(lambda: solver.GetBreakageDelayAfterRelease("s")),
            }
            if solver is not None
            else {},
            "processes": process_names,
            "simulation": {
                "simulating": _safe(study.IsSimulating, False),
                "progress_percent": _safe(study.GetProgress),
                "has_results": _safe(study.HasResults, False),
            },
        },
        "summary": summary,
        "registered_objects": session.registry.list(),
    }


async def rocky_create_project(ctx: Context) -> dict[str, Any]:
    """Create a new, empty Rocky project.

    Any previously open project is replaced and the object registry is reset.
    """
    session = get_session(ctx)
    app = session.ensure_app()
    project = app.CreateProject()
    session.registry.clear()
    record_command(ctx, "CREATE PROJECT")
    return envelope(
        session,
        message="Rocky project created.",
        project_filename=_safe(project.GetProjectFilename, "") or "",
    )


async def rocky_open_project(ctx: Context, path: str) -> dict[str, Any]:
    """Open an existing Rocky project file.

    Parameters
    ----------
    path : str
        Path to the ``.rocky`` project file.

    """
    session = get_session(ctx)
    app = session.ensure_app()
    target = Path(path).expanduser()
    if not target.exists():
        raise ToolError(f"Rocky project file not found: {target}")
    try:
        project = app.OpenProject(str(target))
    except Exception as exc:
        raise ToolError(f"Could not open the Rocky project {target}: {exc}") from exc
    session.registry.clear()
    record_command(ctx, f"OPEN PROJECT {target}")
    return envelope(
        session,
        message=f"Opened Rocky project {target}.",
        project_filename=_safe(project.GetProjectFilename, str(target)),
    )


async def rocky_save_project(ctx: Context, path: str | None = None) -> dict[str, Any]:
    """Save the open Rocky project.

    Parameters
    ----------
    path : str | None, default: None
        Destination file. When omitted, the project is saved to its current
        path.

    """
    session = get_session(ctx)
    project = session.get_project()
    try:
        if path:
            project.SaveProject(str(Path(path).expanduser()))
        else:
            project.SaveProject()
    except Exception as exc:
        raise ToolError(f"Could not save the Rocky project: {exc}") from exc
    record_command(ctx, f"SAVE PROJECT {path or ''}")
    return envelope(
        session,
        message="Rocky project saved.",
        project_filename=_safe(project.GetProjectFilename, "") or "",
    )


async def rocky_close_project(ctx: Context) -> dict[str, Any]:
    """Close the open Rocky project."""
    session = get_session(ctx)
    app = session.ensure_app()
    try:
        app.CloseProject()
    except Exception as exc:
        raise ToolError(f"Could not close the Rocky project: {exc}") from exc
    session.registry.clear()
    record_command(ctx, "CLOSE PROJECT")
    return envelope(session, message="Rocky project closed.")


async def rocky_describe_study(ctx: Context) -> dict[str, Any]:
    """Describe the open project and study.

    Returns the project path, every study element with its class and key
    parameters, the domain and solver settings, the user processes, the
    simulation state, and the identifiers of the registered objects.

    Call this after any setup step to confirm what the study actually
    contains.
    """
    session = get_session(ctx)
    try:
        description = describe_study(session)
    except RuntimeError as exc:
        raise ToolError(str(exc)) from exc
    return envelope(session, **description)


async def rocky_set_study_info(
    ctx: Context,
    name: str | None = None,
    description: str | None = None,
    customer_name: str | None = None,
) -> dict[str, Any]:
    """Record the name, description and customer of the study.

    Parameters
    ----------
    name : str | None, default: None
        Name of the study.
    description : str | None, default: None
        Description of the study.
    customer_name : str | None, default: None
        Customer the study belongs to.

    """
    session = get_session(ctx)
    study = require_study(session)
    applied: dict[str, Any] = {}

    try:
        if name is not None:
            study.SetName(name)
            applied["name"] = name
        if description is not None:
            study.SetDescription(description)
            applied["description"] = description
        if customer_name is not None:
            study.SetCustomerName(customer_name)
            applied["customer_name"] = customer_name
    except Exception as exc:
        raise ToolError(f"Could not set the study information: {exc}") from exc

    if not applied:
        raise ToolError("Nothing to change: supply at least one study field.")

    record_command(ctx, f"SET STUDY INFO {sorted(applied)}")
    return envelope(
        session,
        message="Study information updated.",
        applied=applied,
        name=study.GetName(),
        description=study.GetDescription(),
        customer_name=study.GetCustomerName(),
    )


def register(mcp: Any) -> None:
    """Register the project tools on the MCP server."""
    mcp.tool(tags={SET_PROJECT})(rocky_create_project)
    mcp.tool(tags={SET_PROJECT})(rocky_open_project)
    mcp.tool(tags={SET_PROJECT})(rocky_save_project)
    mcp.tool(tags={SET_PROJECT})(rocky_close_project)
    mcp.tool(tags={SET_PROJECT})(rocky_describe_study)
    mcp.tool(tags={SET_PROJECT})(rocky_set_study_info)
