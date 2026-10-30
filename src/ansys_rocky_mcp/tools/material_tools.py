"""Material and material-interaction tools for the Rocky MCP server."""

from __future__ import annotations

from typing import Any

from fastmcp import Context
from fastmcp.exceptions import ToolError

from ansys_rocky_mcp.tools._common import envelope, get_session, record_command, require_study
from ansys_rocky_mcp.toolsets import SET_SETUP

__all__ = ["register"]


async def rocky_create_material(
    ctx: Context,
    name: str,
    kind: str = "solid",
    density: float | None = None,
    current_density: float | None = None,
    youngs_modulus: float | None = None,
    poisson_ratio: float | None = None,
    specific_heat: float | None = None,
    thermal_conductivity: float | None = None,
    viscosity: float | None = None,
    use_bulk_density: bool | None = None,
    bulk_density: float | None = None,
) -> dict[str, Any]:
    """Create a solid or fluid material for the study.

    Parameters
    ----------
    name : str
        Name of the material. It is how particles and boundaries refer to it.
    kind : str, default: "solid"
        Either ``"solid"`` (the DEM particles) or ``"fluid"`` (the SPH fluid).
    density : float | None, default: None
        Density of the material in kg/m3.
    current_density : float | None, default: None
        Current density in kg/m3, used by the electrical models.
    youngs_modulus : float | None, default: None
        Young's modulus in N/m2. Solids only.
    poisson_ratio : float | None, default: None
        Poisson's ratio. Solids only.
    specific_heat : float | None, default: None
        Specific heat in J/kg.K.
    thermal_conductivity : float | None, default: None
        Thermal conductivity in W/m.K.
    viscosity : float | None, default: None
        Viscosity in Pa.s. Fluids only.
    use_bulk_density : bool | None, default: None
        Whether the bulk density is used instead of the solid density.
    bulk_density : float | None, default: None
        Bulk density in kg/m3.

    """
    session = get_session(ctx)
    study = require_study(session)
    kind = kind.strip().lower()
    if kind not in ("solid", "fluid"):
        raise ToolError(f"Unknown material kind {kind!r}. Expected 'solid' or 'fluid'.")

    try:
        collection = study.GetMaterialCollection()
    except Exception as exc:
        raise ToolError(f"Could not read the material collection: {exc}") from exc

    try:
        if kind == "fluid":
            material = collection.AddFluidMaterial()
        else:
            material = collection.AddSolidMaterial()
    except Exception as exc:
        raise ToolError(f"Could not create the material: {exc}") from exc

    try:
        material.SetName(name)
        if density is not None:
            material.SetDensity(density, "kg/m3")
        if current_density is not None and kind == "solid":
            material.SetCurrentDensity(current_density, "kg/m3")
        if youngs_modulus is not None and kind == "solid":
            material.SetYoungsModulus(youngs_modulus, "N/m2")
        if poisson_ratio is not None and kind == "solid":
            material.SetPoissonRatio(poisson_ratio)
        if specific_heat is not None:
            material.SetSpecificHeat(specific_heat, "J/kg.K")
        if thermal_conductivity is not None:
            material.SetThermalConductivity(thermal_conductivity, "W/m.K")
        if viscosity is not None and kind == "fluid":
            material.SetViscosity(viscosity, "Pa.s")
        if use_bulk_density is not None and kind == "solid":
            material.SetUseBulkDensity(use_bulk_density)
        if bulk_density is not None and kind == "solid":
            material.SetBulkDensity(bulk_density, "kg/m3")
    except Exception as exc:
        raise ToolError(f"Could not configure the material {name!r}: {exc}") from exc

    ident = session.registry.add(
        "material", material, label=name, meta={"name": name, "kind": kind}
    )
    record_command(ctx, f"CREATE MATERIAL {name} ({kind})")

    return envelope(
        session,
        message=f"Created the {kind} material {name!r}.",
        material_id=ident,
        name=name,
        kind=kind,
        density=material.GetDensity("kg/m3"),
    )


async def rocky_set_material_interaction(
    ctx: Context,
    first_material: str,
    second_material: str,
    static_friction: float | None = None,
    dynamic_friction: float | None = None,
    restitution_coefficient: float | None = None,
    tangential_stiffness_ratio: float | None = None,
    adhesive_fraction: float | None = None,
    adhesive_distance: float | None = None,
    contact_stiffness_multiplier: float | None = None,
    surface_energy: float | None = None,
) -> dict[str, Any]:
    """Set how two materials interact.

    Parameters
    ----------
    first_material : str
        Name of the first material of the pair.
    second_material : str
        Name of the second material of the pair.
    static_friction : float | None, default: None
        Static friction coefficient.
    dynamic_friction : float | None, default: None
        Dynamic friction coefficient.
    restitution_coefficient : float | None, default: None
        Restitution coefficient of the contact.
    tangential_stiffness_ratio : float | None, default: None
        Tangential stiffness ratio of the contact.
    adhesive_fraction : float | None, default: None
        Adhesive fraction of the contact.
    adhesive_distance : float | None, default: None
        Adhesive distance in m.
    contact_stiffness_multiplier : float | None, default: None
        Multiplier of the contact stiffness.
    surface_energy : float | None, default: None
        Surface energy of the contact.

    """
    session = get_session(ctx)
    study = require_study(session)
    try:
        collection = study.GetMaterialsInteractionCollection()
        interaction = collection.GetMaterialsInteraction(first_material, second_material)
    except Exception as exc:
        raise ToolError(
            f"Could not get the interaction between {first_material!r} and "
            f"{second_material!r}: {exc}"
        ) from exc

    applied: dict[str, Any] = {}

    def apply(name: str, setter: str, value: Any, unit: str | None = None) -> None:
        if value is None:
            return
        try:
            if unit is None:
                getattr(interaction, setter)(value)
            else:
                getattr(interaction, setter)(value, unit)
            applied[name] = value
        except Exception as exc:
            raise ToolError(f"Could not set {name}: {exc}") from exc

    apply("static_friction", "SetStaticFriction", static_friction)
    apply("dynamic_friction", "SetDynamicFriction", dynamic_friction)
    apply("restitution_coefficient", "SetRestitutionCoefficient", restitution_coefficient)
    apply("tangential_stiffness_ratio", "SetTangentialStiffnessRatio", tangential_stiffness_ratio)
    apply("adhesive_fraction", "SetAdhesiveFraction", adhesive_fraction)
    apply("adhesive_distance", "SetAdhesiveDistance", adhesive_distance, "m")
    apply(
        "contact_stiffness_multiplier",
        "SetContactStiffnessMultiplier",
        contact_stiffness_multiplier,
    )
    apply("surface_energy", "SetSurfaceEnergy", surface_energy, "J/m2")

    if not applied:
        raise ToolError("Nothing to change: supply at least one interaction property.")

    record_command(
        ctx, f"SET MATERIAL INTERACTION {first_material} {second_material} {sorted(applied)}"
    )

    return envelope(
        session,
        message=(f"Updated the interaction between {first_material!r} and {second_material!r}."),
        first_material=first_material,
        second_material=second_material,
        applied=applied,
        static_friction=interaction.GetStaticFriction(),
        dynamic_friction=interaction.GetDynamicFriction(),
        restitution_coefficient=interaction.GetRestitutionCoefficient(),
    )


def register(mcp: Any) -> None:
    """Register the material tools on the MCP server."""
    mcp.tool(tags={SET_SETUP})(rocky_create_material)
    mcp.tool(tags={SET_SETUP})(rocky_set_material_interaction)
