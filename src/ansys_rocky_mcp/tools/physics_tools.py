"""Physics settings tools for the Rocky MCP server."""

from __future__ import annotations

from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import envelope, get_session, record_command, require_study
from ansys_rocky_mcp.toolsets import SET_SETUP

__all__ = ["register"]


async def rocky_set_physics(
    ctx: Context,
    gravity_x: float | None = None,
    gravity_y: float | None = None,
    gravity_z: float | None = None,
    gravity_start_time: float | None = None,
    gravity_stop_time: float | None = None,
    adhesion_model: str | None = None,
    normal_force_model: str | None = None,
    restitution_model: str | None = None,
    rolling_resistance_model: str | None = None,
    tangential_force_model: str | None = None,
    impact_energy_model: str | None = None,
    enable_thermal_model: bool | None = None,
    close_packing_volume_fraction: float | None = None,
    numerical_softening_factor: float | None = None,
    search_distance_multiplier: float | None = None,
    update_distance_multiplier: float | None = None,
    time_unit: str = "s",
) -> dict[str, Any]:
    """Set the physics of the study.

    These are the contact and gravity models that decide how the particles
    behave. Set them before running the simulation.

    Parameters
    ----------
    gravity_x : float | None, default: None
        Gravity component along X in m/s2.
    gravity_y : float | None, default: None
        Gravity component along Y in m/s2.
    gravity_z : float | None, default: None
        Gravity component along Z in m/s2.
    gravity_start_time : float | None, default: None
        Time at which gravity starts.
    gravity_stop_time : float | None, default: None
        Time at which gravity stops.
    adhesion_model : str | None, default: None
        Adhesion model, for example ``"constant"``.
    normal_force_model : str | None, default: None
        Normal force model, for example ``"linear_hysteresis"``.
    restitution_model : str | None, default: None
        Restitution model, for example ``"constant"``.
    rolling_resistance_model : str | None, default: None
        Rolling resistance model, for example ``"type_3"``.
    tangential_force_model : str | None, default: None
        Tangential force model, for example ``"elastic_coulomb"``.
    impact_energy_model : str | None, default: None
        Impact energy model.
    enable_thermal_model : bool | None, default: None
        Whether the thermal model is enabled.
    close_packing_volume_fraction : float | None, default: None
        Close packing volume fraction of the particles.
    numerical_softening_factor : float | None, default: None
        Numerical softening factor of the contact model.
    search_distance_multiplier : float | None, default: None
        Multiplier of the neighbour search distance.
    update_distance_multiplier : float | None, default: None
        Multiplier of the neighbour update distance.
    time_unit : str, default: "s"
        Unit of the gravity times.

    """
    session = get_session(ctx)
    study = require_study(session)
    try:
        physics = study.GetPhysics()
    except Exception as exc:
        raise ToolError(f"Could not read the physics of the study: {exc}") from exc

    applied: dict[str, Any] = {}

    def apply(name: str, setter: str, value: Any) -> None:
        if value is None:
            return
        try:
            getattr(physics, setter)(value)
            applied[name] = value
        except Exception as exc:
            raise ToolError(f"Could not set {name}: {exc}") from exc

    try:
        apply("gravity_x", "SetGravityXDirection", gravity_x)
        apply("gravity_y", "SetGravityYDirection", gravity_y)
        apply("gravity_z", "SetGravityZDirection", gravity_z)
        apply("gravity_start_time", "SetGravityStartTime", gravity_start_time)
        apply("gravity_stop_time", "SetGravityStopTime", gravity_stop_time)
        apply("adhesion_model", "SetAdhesionModel", adhesion_model)
        apply("normal_force_model", "SetNormalForceModel", normal_force_model)
        apply("restitution_model", "SetRestitutionModel", restitution_model)
        apply("rolling_resistance_model", "SetRollingResistanceModel", rolling_resistance_model)
        apply("tangential_force_model", "SetTangentialForceModel", tangential_force_model)
        apply("impact_energy_model", "SetImpactEnergyModel", impact_energy_model)
        apply("enable_thermal_model", "SetEnableThermalModel", enable_thermal_model)
        apply(
            "close_packing_volume_fraction",
            "SetClosePackingVolumeFraction",
            close_packing_volume_fraction,
        )
        apply(
            "numerical_softening_factor",
            "SetNumericalSofteningFactor",
            numerical_softening_factor,
        )
        apply(
            "search_distance_multiplier", "SetSearchDistanceMultiplier", search_distance_multiplier
        )
        apply(
            "update_distance_multiplier", "SetUpdateDistanceMultiplier", update_distance_multiplier
        )
    except ToolError:
        raise

    if not applied:
        raise ToolError("Nothing to change: supply at least one physics setting.")

    record_command(ctx, f"SET PHYSICS {sorted(applied)}")

    valid_models: dict[str, list[str]] = {}
    for label, getter in (
        ("adhesion_model", "GetValidAdhesionModelValues"),
        ("normal_force_model", "GetValidNormalForceModelValues"),
        ("restitution_model", "GetValidRestitutionModelValues"),
        ("rolling_resistance_model", "GetValidRollingResistanceModelValues"),
        ("tangential_force_model", "GetValidTangentialForceModelValues"),
        ("impact_energy_model", "GetValidImpactEnergyModelValues"),
    ):
        try:
            valid_models[label] = list(getattr(physics, getter)())
        except Exception:
            valid_models[label] = []

    return envelope(
        session,
        message="Physics updated.",
        applied=applied,
        gravity={
            "x": physics.GetGravityXDirection(),
            "y": physics.GetGravityYDirection(),
            "z": physics.GetGravityZDirection(),
            "start_time": physics.GetGravityStartTime(time_unit),
            "stop_time": physics.GetGravityStopTime(time_unit),
        },
        valid_models=valid_models,
    )


def register(mcp: Any) -> None:
    """Register the physics tools on the MCP server."""
    mcp.tool(tags={SET_SETUP})(rocky_set_physics)
