"""SPH (smoothed particle hydrodynamics) tools for the Rocky MCP server."""

from __future__ import annotations

from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import envelope, get_session, record_command, require_study
from ansys_rocky_mcp.toolsets import SET_SETUP

__all__ = ["register"]


async def rocky_set_sph_settings(
    ctx: Context,
    enabled: bool = True,
    fluid_material: str | None = None,
    eulerian_solution: bool | None = None,
    atmospheric_pressure: float | None = None,
    kernel_type: str | None = None,
) -> dict[str, Any]:
    """Configure the SPH settings of the study.

    SPH is the fluid mode of Rocky. It needs a fluid material, which you
    create with ``rocky_create_material`` using ``kind="fluid"``.

    Parameters
    ----------
    enabled : bool, default: True
        Whether SPH is enabled.
    fluid_material : str | None, default: None
        Name of the fluid material used by the SPH solver.
    eulerian_solution : bool | None, default: None
        Whether the Eulerian solution is enabled.
    atmospheric_pressure : float | None, default: None
        Atmospheric pressure in Pa.
    kernel_type : str | None, default: None
        SPH kernel type.

    """
    session = get_session(ctx)
    study = require_study(session)
    try:
        settings = study.GetSphSettings()
    except Exception as exc:
        raise ToolError(f"Could not read the SPH settings: {exc}") from exc

    applied: dict[str, Any] = {}
    try:
        settings.SetEnabled(bool(enabled))
        applied["enabled"] = bool(enabled)
        if fluid_material is not None:
            settings.SetFluidMaterial(fluid_material)
            applied["fluid_material"] = fluid_material
        if eulerian_solution is not None:
            settings.SetEulerianSolutionEnabled(bool(eulerian_solution))
            applied["eulerian_solution"] = bool(eulerian_solution)
        if atmospheric_pressure is not None:
            settings.SetAtmosphericPressure(atmospheric_pressure, "Pa")
            applied["atmospheric_pressure"] = atmospheric_pressure
        if kernel_type is not None:
            settings.SetKernelType(kernel_type)
            applied["kernel_type"] = kernel_type
    except Exception as exc:
        raise ToolError(f"Could not configure the SPH settings: {exc}") from exc

    record_command(ctx, f"SET SPH {sorted(applied)}")
    return envelope(
        session,
        message="SPH settings updated.",
        applied=applied,
        enabled=bool(settings.GetEnabled()),
        fluid_material=settings.GetFluidMaterial(),
    )


async def rocky_create_fluid_inlet(
    ctx: Context,
    surface_id: str,
    name: str | None = None,
    boundary_condition: str = "velocity",
    velocity: float | None = None,
    mass_flow_rate: float | None = None,
    temperature: float | None = None,
    start_time: float | None = None,
    stop_time: float | None = None,
) -> dict[str, Any]:
    """Create a fluid inlet on a surface.

    Parameters
    ----------
    surface_id : str
        Identifier of the surface acting as the entry point.
    name : str | None, default: None
        Name of the inlet.
    boundary_condition : str, default: "velocity"
        Boundary condition of the inlet, for example ``"velocity"``,
        ``"mass_flow"`` or ``"pressure"``.
    velocity : float | None, default: None
        Inlet velocity in m/s.
    mass_flow_rate : float | None, default: None
        Inlet mass flow rate in kg/s.
    temperature : float | None, default: None
        Inlet temperature in degC.
    start_time : float | None, default: None
        Time at which the injection starts.
    stop_time : float | None, default: None
        Time at which the injection stops.

    """
    session = get_session(ctx)
    study = require_study(session)

    try:
        surface = session.registry.resolve(surface_id, "surface")
    except KeyError as exc:
        raise ToolError(str(exc)) from exc

    try:
        collection = study.GetInletsOutletsCollection()
        inlet = collection.AddFluidInlet()
    except Exception as exc:
        raise ToolError(f"Could not create the fluid inlet: {exc}") from exc

    try:
        inlet.SetEntryPoint(surface)
        if name:
            inlet.SetName(name)
        inlet.SetBoundaryCondition(boundary_condition)
        if velocity is not None:
            inlet.SetVelocity(velocity, "m/s")
        if mass_flow_rate is not None:
            inlet.SetMassFlowRate(mass_flow_rate, "kg/s")
        if temperature is not None:
            inlet.SetTemperature(temperature, "degC")
        if start_time is not None:
            inlet.SetStartTime(start_time, "s")
        if stop_time is not None:
            inlet.SetStopTime(stop_time, "s")
    except Exception as exc:
        raise ToolError(f"Could not configure the fluid inlet: {exc}") from exc

    ident = session.registry.add(
        "inlet",
        inlet,
        label=name or "Fluid inlet",
        meta={"surface_id": surface_id, "kind": "fluid"},
    )
    record_command(ctx, f"CREATE FLUID INLET {surface_id}")
    return envelope(
        session,
        message="Created a fluid inlet.",
        inlet_id=ident,
        surface_id=surface_id,
        boundary_condition=inlet.GetBoundaryCondition(),
    )


def register(mcp: Any) -> None:
    """Register the SPH tools on the MCP server."""
    mcp.tool(tags={SET_SETUP})(rocky_set_sph_settings)
    mcp.tool(tags={SET_SETUP})(rocky_create_fluid_inlet)
