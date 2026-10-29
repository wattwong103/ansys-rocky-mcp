"""Study setup tools: geometry, particles, inlets, outlets, domain and solver."""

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
from ansys_rocky_mcp.toolsets import SET_SETUP

__all__ = ["register"]

SURFACE_KINDS = ("circular", "rectangular")


def _resolve(session: Any, object_id: str, category: str) -> Any:
    """Resolve a registered object id into the live Rocky object."""
    try:
        return session.registry.resolve(object_id, category)
    except KeyError as exc:
        raise ToolError(str(exc)) from exc


async def rocky_import_wall(
    ctx: Context,
    path: str,
    scale: float = 1.0,
    name_prefix: str | None = None,
) -> dict[str, Any]:
    """Import a geometry file as a Rocky wall.

    Parameters
    ----------
    path : str
        Path to the geometry file (STL, OBJ and the formats Rocky supports).
    scale : float, default: 1.0
        Import scale factor applied to the geometry.
    name_prefix : str | None, default: None
        Prefix for the created wall names.

    """
    session = get_session(ctx)
    study = require_study(session)
    target = Path(path).expanduser()
    if not target.exists():
        raise ToolError(f"Geometry file not found: {target}")
    try:
        walls = study.ImportWall(
            str(target),
            import_scale=scale,
            custom_name_prefix=name_prefix,
        )
    except TypeError:
        # Older Rocky builds do not accept every keyword argument.
        walls = study.ImportWall(str(target))
    except Exception as exc:
        raise ToolError(f"Could not import the wall {target}: {exc}") from exc

    walls = list(walls or [])
    ids = [session.registry.add("wall", wall, label=f"Wall from {target.name}") for wall in walls]
    record_command(ctx, f"IMPORT WALL {target}")
    return envelope(
        session,
        message=f"Imported {len(walls)} wall(s) from {target}.",
        wall_ids=ids,
        walls=[
            {"id": ident, "name": getattr(wall, "GetName", lambda: "")()}
            for ident, wall in zip(ids, walls, strict=True)
        ],
    )


async def rocky_create_surface(
    ctx: Context,
    kind: str = "circular",
    center: list[float] | None = None,
    radius: float | None = None,
    length: float | None = None,
    width: float | None = None,
    unit: str = "m",
    name: str | None = None,
) -> dict[str, Any]:
    """Create a circular or rectangular Rocky surface.

    Parameters
    ----------
    kind : str, default: "circular"
        Either ``"circular"`` or ``"rectangular"``.
    center : list[float] | None, default: None
        Center of the surface as ``[x, y, z]``.
    radius : float | None, default: None
        Maximum radius. Required for a circular surface.
    length : float | None, default: None
        Length. Required for a rectangular surface.
    width : float | None, default: None
        Width. Required for a rectangular surface.
    unit : str, default: "m"
        Unit of every length value.
    name : str | None, default: None
        Name for the created surface.

    """
    session = get_session(ctx)
    study = require_study(session)
    kind = kind.strip().lower()
    if kind not in SURFACE_KINDS:
        raise ToolError(f"Unknown surface kind {kind!r}. Expected one of {SURFACE_KINDS}.")

    if kind == "circular":
        surface = study.CreateCircularSurface()
    else:
        surface = study.CreateRectangularSurface()

    if center is not None:
        try:
            surface.SetCenter(list(center), unit=unit)
        except Exception as exc:
            raise ToolError(f"Could not set the surface center: {exc}") from exc

    try:
        if kind == "circular":
            if radius is not None:
                surface.SetMaxRadius(radius, unit=unit)
        else:
            if length is not None:
                surface.SetLength(length, unit=unit)
            if width is not None:
                surface.SetWidth(width, unit=unit)
    except Exception as exc:
        raise ToolError(f"Could not size the {kind} surface: {exc}") from exc

    if name:
        try:
            surface.SetName(name)
        except Exception:  # pragma: no cover - naming is best effort
            pass

    ident = session.registry.add(
        "surface",
        surface,
        label=name or f"{kind.title()} surface",
        meta={"kind": kind},
    )
    record_command(ctx, f"CREATE SURFACE {kind}")
    return envelope(
        session,
        message=f"Created a {kind} surface.",
        surface_id=ident,
        kind=kind,
        name=getattr(surface, "GetName", lambda: name or "")(),
    )


async def rocky_create_particle(
    ctx: Context,
    shape: str = "sphere",
    sieve_size: float | None = None,
    unit: str = "m",
    name: str | None = None,
) -> dict[str, Any]:
    """Create a Rocky particle definition.

    Parameters
    ----------
    shape : str, default: "sphere"
        Particle shape, for example ``"sphere"`` or ``"sphero_cylinder"``.
    sieve_size : float | None, default: None
        Sieve size of the particle. This sets the particle mass and therefore
        the particle throughput for a given mass flow.
    unit : str, default: "m"
        Unit of the sieve size.
    name : str | None, default: None
        Name for the created particle.

    """
    session = get_session(ctx)
    study = require_study(session)
    particle = study.CreateParticle()
    try:
        particle.SetShape(shape)
        if sieve_size is not None:
            particle.SetMinimumSize(sieve_size, unit=unit)
        if name:
            particle.SetName(name)
    except Exception as exc:
        raise ToolError(f"Could not configure the particle: {exc}") from exc

    ident = session.registry.add(
        "particle",
        particle,
        label=name or f"Particle ({shape})",
        meta={"shape": shape, "sieve_size": sieve_size, "unit": unit},
    )
    record_command(ctx, f"CREATE PARTICLE {shape}")
    return envelope(
        session,
        message=f"Created a particle definition with shape {shape!r}.",
        particle_id=ident,
        shape=shape,
        name=getattr(particle, "GetName", lambda: name or "")(),
    )


async def rocky_create_inlet(
    ctx: Context,
    surface_id: str,
    particle_id: str,
    mass_flow_rate: float,
    unit: str = "t/h",
) -> dict[str, Any]:
    """Create a particle inlet on a surface and set its mass flow rate.

    Parameters
    ----------
    surface_id : str
        Identifier of the surface acting as the entry point.
    particle_id : str
        Identifier of the particle definition fed by the inlet.
    mass_flow_rate : float
        Mass flow rate of the inlet.
    unit : str, default: "t/h"
        Unit of the mass flow rate.

    """
    session = get_session(ctx)
    study = require_study(session)
    surface = _resolve(session, surface_id, "surface")
    particle = _resolve(session, particle_id, "particle")

    try:
        inlet = study.CreateParticleInlet(entry_point=surface, particle=particle)
    except TypeError:
        inlet = study.CreateParticleInlet(surface, particle)
    except Exception as exc:
        raise ToolError(f"Could not create the particle inlet: {exc}") from exc

    try:
        properties = inlet.GetInputPropertiesList()
        if not properties:
            # Some Rocky builds create the inlet without an entry; add one the
            # way the official Rocky scripts do.
            properties = inlet.GetInputPropertiesList().New()
        else:
            properties = properties[0]
        try:
            if properties.GetParticle() is None:
                properties.SetParticle(getattr(particle, "GetName", lambda: particle_id)())
        except Exception:
            pass
        properties.SetMassFlowRate(mass_flow_rate, unit=unit)
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(f"Could not set the inlet mass flow rate: {exc}") from exc

    record_command(ctx, f"CREATE INLET {surface_id} {particle_id} {mass_flow_rate} {unit}")

    ident = session.registry.add(
        "inlet",
        inlet,
        label=f"Inlet on {surface_id}",
        meta={"surface_id": surface_id, "particle_id": particle_id},
    )
    return envelope(
        session,
        message=f"Created a particle inlet with a mass flow of {mass_flow_rate} {unit}.",
        inlet_id=ident,
        surface_id=surface_id,
        particle_id=particle_id,
        mass_flow_rate=mass_flow_rate,
        unit=unit,
    )


async def rocky_create_outlet(ctx: Context, surface_id: str) -> dict[str, Any]:
    """Create a Rocky outlet on a surface.

    Parameters
    ----------
    surface_id : str
        Identifier of the surface acting as the exit point.

    """
    session = get_session(ctx)
    study = require_study(session)
    surface = _resolve(session, surface_id, "surface")
    try:
        outlet = study.CreateOutlet(surface)
    except Exception as exc:
        raise ToolError(f"Could not create the outlet: {exc}") from exc

    ident = session.registry.add(
        "outlet",
        outlet,
        label=f"Outlet on {surface_id}",
        meta={"surface_id": surface_id},
    )
    record_command(ctx, f"CREATE OUTLET {surface_id}")
    return envelope(
        session,
        message="Created an outlet.",
        outlet_id=ident,
        surface_id=surface_id,
    )


async def rocky_set_domain(
    ctx: Context,
    min_values: list[float] | None = None,
    max_values: list[float] | None = None,
    use_boundary_limits: bool | None = None,
    cartesian_periodic_directions: str | None = None,
    periodic_at_geometry_limits: bool | None = None,
    domain_type: str | None = None,
    unit: str = "m",
) -> dict[str, Any]:
    """Configure the Rocky domain limits.

    Parameters
    ----------
    min_values : list[float] | None, default: None
        Minimum domain coordinates as ``[x, y, z]``.
    max_values : list[float] | None, default: None
        Maximum domain coordinates as ``[x, y, z]``.
    use_boundary_limits : bool | None, default: None
        Whether Rocky uses the boundary limits of the imported geometry.
    cartesian_periodic_directions : str | None, default: None
        Periodic directions, for example ``"X"`` or ``"none"``.
    periodic_at_geometry_limits : bool | None, default: None
        Whether the periodicity follows the geometry limits.
    domain_type : str | None, default: None
        Domain type, for example ``"rectangular"`` or ``"cylindrical"``.
    unit : str, default: "m"
        Unit of the domain coordinates.

    """
    session = get_session(ctx)
    study = require_study(session)
    domain = study.GetDomainSettings()
    try:
        if use_boundary_limits is True:
            domain.EnableUseBoundaryLimits()
        elif use_boundary_limits is False:
            domain.DisableUseBoundaryLimits()
        if min_values is not None:
            domain.SetCoordinateLimitsMinValues(list(min_values), unit=unit)
        if max_values is not None:
            domain.SetCoordinateLimitsMaxValues(list(max_values), unit=unit)
        if cartesian_periodic_directions is not None:
            domain.SetCartesianPeriodicDirections(cartesian_periodic_directions)
        if periodic_at_geometry_limits is True:
            domain.EnablePeriodicAtGeometryLimits()
        elif periodic_at_geometry_limits is False:
            domain.DisablePeriodicAtGeometryLimits()
        if domain_type is not None:
            domain.SetDomainType(domain_type)
    except Exception as exc:
        raise ToolError(f"Could not configure the domain: {exc}") from exc

    record_command(ctx, "SET DOMAIN")
    return envelope(
        session,
        message="Domain settings updated.",
        min_m=list(domain.GetCoordinateLimitsMinValues("m")),
        max_m=list(domain.GetCoordinateLimitsMaxValues("m")),
        use_boundary_limits=bool(domain.GetUseBoundaryLimits()),
        cartesian_periodic_directions=domain.GetCartesianPeriodicDirections(),
        periodic_at_geometry_limits=bool(domain.GetPeriodicAtGeometryLimits()),
        domain_type=domain.GetDomainType(),
    )


async def rocky_set_simulation_settings(
    ctx: Context,
    duration: float | None = None,
    time_interval: float | None = None,
    processors: int | None = None,
    execution_mode: str | None = None,
    simulation_target: str | None = None,
    use_compressed_files: bool | None = None,
    unit: str = "s",
) -> dict[str, Any]:
    """Configure the Rocky solver settings.

    Parameters
    ----------
    duration : float | None, default: None
        Total simulation duration.
    time_interval : float | None, default: None
        Interval between the stored output time steps.
    processors : int | None, default: None
        Number of processors used by the solver.
    execution_mode : str | None, default: None
        Execution mode, for example ``"parallel"`` or ``"serial"``.
    simulation_target : str | None, default: None
        Simulation target, for example ``"CPU"`` or ``"GPU"``.
    use_compressed_files : bool | None, default: None
        Whether the results are written as compressed files.
    unit : str, default: "s"
        Unit of the duration and the time interval.

    """
    session = get_session(ctx)
    study = require_study(session)
    solver = study.GetSolver()
    try:
        if duration is not None:
            solver.SetSimulationDuration(duration, unit=unit)
        if time_interval is not None:
            solver.SetTimeInterval(time_interval, unit=unit)
        if processors is not None:
            solver.SetNumberOfProcessors(int(processors))
        if execution_mode is not None:
            solver.SetExecutionMode(execution_mode)
        if simulation_target is not None:
            solver.SetSimulationTarget(simulation_target)
        if use_compressed_files is not None:
            solver.SetUseCompressedFiles(use_compressed_files)
    except Exception as exc:
        raise ToolError(f"Could not configure the solver: {exc}") from exc

    record_command(ctx, "SET SOLVER")
    return envelope(
        session,
        message="Solver settings updated.",
        duration_s=solver.GetSimulationDuration("s"),
        time_interval_s=solver.GetTimeInterval("s"),
        processors=solver.GetNumberOfProcessors(),
        execution_mode=solver.GetExecutionMode(),
        simulation_target=solver.GetSimulationTarget(),
        use_compressed_files=bool(solver.GetUseCompressedFiles()),
    )


async def rocky_set_motion(
    ctx: Context,
    kind: str,
    targets: list[str],
    angular_velocity: list[float] | None = None,
    linear_velocity: list[float] | None = None,
    unit: str = "rad/s",
    start_time: float = 0.0,
    stop_time: float = 1000.0,
) -> dict[str, Any]:
    """Apply a rotation or translation motion to one or more study objects.

    Parameters
    ----------
    kind : str
        Either ``"rotation"`` or ``"translation"``.
    targets : list[str]
        Identifiers of the objects the motion is applied to, for example
        ``["surface_1"]``.
    angular_velocity : list[float] | None, default: None
        Angular velocity vector as ``[wx, wy, wz]``. Required for a rotation.
    linear_velocity : list[float] | None, default: None
        Linear velocity vector as ``[vx, vy, vz]``. Required for a translation.
    unit : str, default: "rad/s"
        Unit of the angular velocity, for example ``"rad/s"`` or ``"deg/s"``.
        Translations always use ``"m/s"``.
    start_time : float, default: 0.0
        Start time of the motion in seconds.
    stop_time : float, default: 1000.0
        Stop time of the motion in seconds.

    """
    session = get_session(ctx)
    study = require_study(session)
    kind = kind.strip().lower()
    if kind not in ("rotation", "translation"):
        raise ToolError(f"Unknown motion kind {kind!r}. Expected 'rotation' or 'translation'.")
    if not targets:
        raise ToolError("At least one target object id is required.")

    try:
        source = study.GetMotionFrameSource()
        frame = source.NewFrame()
    except Exception as exc:
        raise ToolError(f"Could not create a motion frame: {exc}") from exc

    try:
        if kind == "rotation":
            if angular_velocity is None:
                raise ToolError("A rotation requires 'angular_velocity'.")
            frame.AddRotationMotion(
                start_time=(start_time, "s"),
                stop_time=(stop_time, "s"),
                angular_velocity=(tuple(angular_velocity), unit),
            )
        else:
            if linear_velocity is None:
                raise ToolError("A translation requires 'linear_velocity'.")
            frame.AddTranslationMotion(
                start_time=(start_time, "s"),
                stop_time=(stop_time, "s"),
                velocity=(tuple(linear_velocity), "m/s"),
            )
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(f"Could not define the motion: {exc}") from exc

    applied: list[str] = []
    for target_id in targets:
        obj = _resolve(session, target_id, None)
        try:
            frame.ApplyTo(obj)
        except Exception as exc:
            raise ToolError(f"Could not apply the motion to {target_id}: {exc}") from exc
        applied.append(target_id)

    ident = session.registry.add(
        "motion",
        frame,
        label=f"{kind} motion",
        meta={"kind": kind, "targets": applied},
    )
    return envelope(
        session,
        message=f"Applied a {kind} motion to {len(applied)} object(s).",
        motion_id=ident,
        kind=kind,
        targets=applied,
    )


async def rocky_set_wall_properties(
    ctx: Context,
    wall_id: str,
    name: str | None = None,
    boundary_mass: float | None = None,
    translation: list[float] | None = None,
    material: str | None = None,
    temperature: float | None = None,
    thermal_boundary_condition_type: str | None = None,
    unit: str = "m",
) -> dict[str, Any]:
    """Set the properties of an imported wall.

    Parameters
    ----------
    wall_id : str
        Identifier of the wall.
    name : str | None, default: None
        New name of the wall.
    boundary_mass : float | None, default: None
        Mass of the boundary in kg.
    translation : list[float] | None, default: None
        Translation of the boundary as ``[x, y, z]``.
    material : str | None, default: None
        Name of the material assigned to the boundary.
    temperature : float | None, default: None
        Boundary temperature.
    thermal_boundary_condition_type : str | None, default: None
        Thermal boundary condition type, for example
        ``"prescribed_temperature"``.
    unit : str, default: "m"
        Unit of the translation.

    """
    session = get_session(ctx)
    wall = _resolve(session, wall_id, "wall")
    applied: dict[str, Any] = {}

    def apply(label: str, setter: str, value: Any) -> None:
        if value is None:
            return
        try:
            getattr(wall, setter)(value)
            applied[label] = value
        except Exception as exc:
            raise ToolError(f"Could not set {label}: {exc}") from exc

    try:
        apply("name", "SetName", name)
        if boundary_mass is not None:
            wall.SetBoundaryMass(boundary_mass, "kg")
            applied["boundary_mass"] = boundary_mass
        if translation is not None:
            wall.SetTranslation(list(translation), unit)
            applied["translation"] = list(translation)
        if material is not None:
            wall.SetMaterial(material)
            applied["material"] = material
        if temperature is not None:
            wall.SetTemperature(temperature, "degC")
            applied["temperature"] = temperature
        apply(
            "thermal_boundary_condition_type",
            "SetThermalBoundaryConditionType",
            thermal_boundary_condition_type,
        )
    except ToolError:
        raise

    if not applied:
        raise ToolError("Nothing to change: supply at least one wall property.")

    record_command(ctx, f"SET WALL {wall_id} {sorted(applied)}")
    return envelope(session, message="Wall properties updated.", wall_id=wall_id, applied=applied)


async def rocky_set_surface_properties(
    ctx: Context,
    surface_id: str,
    name: str | None = None,
    orientation_angles: list[float] | None = None,
    radius: float | None = None,
    length: float | None = None,
    width: float | None = None,
    center: list[float] | None = None,
    unit: str = "m",
) -> dict[str, Any]:
    """Set the properties of a surface.

    Parameters
    ----------
    surface_id : str
        Identifier of the surface.
    name : str | None, default: None
        New name of the surface.
    orientation_angles : list[float] | None, default: None
        Orientation of the surface as three angles, for example ``[0, 0, 90]``.
    radius : float | None, default: None
        Maximum radius of a circular surface.
    length : float | None, default: None
        Length of a rectangular surface.
    width : float | None, default: None
        Width of a rectangular surface.
    center : list[float] | None, default: None
        Center of the surface as ``[x, y, z]``.
    unit : str, default: "m"
        Unit of every length value.

    """
    session = get_session(ctx)
    surface = _resolve(session, surface_id, "surface")
    applied: dict[str, Any] = {}

    def apply(label: str, setter: str, value: Any) -> None:
        if value is None:
            return
        try:
            getattr(surface, setter)(value)
            applied[label] = value
        except Exception as exc:
            raise ToolError(f"Could not set {label}: {exc}") from exc

    try:
        apply("name", "SetName", name)
        if orientation_angles is not None:
            surface.SetOrientationFromAngles(tuple(orientation_angles))
            applied["orientation_angles"] = list(orientation_angles)
        if radius is not None:
            surface.SetMaxRadius(radius, unit=unit)
            applied["radius"] = radius
        if length is not None:
            surface.SetLength(length, unit=unit)
            applied["length"] = length
        if width is not None:
            surface.SetWidth(width, unit=unit)
            applied["width"] = width
        if center is not None:
            surface.SetCenter(list(center), unit=unit)
            applied["center"] = list(center)
    except ToolError:
        raise

    if not applied:
        raise ToolError("Nothing to change: supply at least one surface property.")

    record_command(ctx, f"SET SURFACE {surface_id} {sorted(applied)}")
    return envelope(
        session, message="Surface properties updated.", surface_id=surface_id, applied=applied
    )


async def rocky_set_particle_properties(
    ctx: Context,
    particle_id: str,
    shape: str | None = None,
    material: str | None = None,
    size_type: str | None = None,
    rolling_resistance: float | None = None,
    internal_friction: float | None = None,
    number_of_corners: int | None = None,
    horizontal_aspect_ratio: float | None = None,
    vertical_aspect_ratio: float | None = None,
    enable_random_angle: bool | None = None,
    random_angles_half_range: list[float] | None = None,
) -> dict[str, Any]:
    """Set the properties of a particle definition.

    Parameters
    ----------
    particle_id : str
        Identifier of the particle.
    shape : str | None, default: None
        Particle shape, for example ``"sphere"`` or ``"polyhedron"``.
    material : str | None, default: None
        Name of the material assigned to the particle.
    size_type : str | None, default: None
        Size type, for example ``"sieve"`` or ``"equivalent_diameter"``.
    rolling_resistance : float | None, default: None
        Rolling resistance of the particle.
    internal_friction : float | None, default: None
        Internal friction between particles of the same material.
    number_of_corners : int | None, default: None
        Number of corners of a polyhedron.
    horizontal_aspect_ratio : float | None, default: None
        Horizontal aspect ratio of a polyhedron.
    vertical_aspect_ratio : float | None, default: None
        Vertical aspect ratio of a polyhedron.
    enable_random_angle : bool | None, default: None
        Whether a random orientation is applied.
    random_angles_half_range : list[float] | None, default: None
        Random angle half range as ``[x, y, z]`` in degrees.

    """
    session = get_session(ctx)
    particle = _resolve(session, particle_id, "particle")
    applied: dict[str, Any] = {}

    def apply(label: str, setter: str, value: Any) -> None:
        if value is None:
            return
        try:
            getattr(particle, setter)(value)
            applied[label] = value
        except Exception as exc:
            raise ToolError(f"Could not set {label}: {exc}") from exc

    try:
        apply("shape", "SetShape", shape)
        if material is not None:
            particle.SetMaterial(material)
            applied["material"] = material
        apply("size_type", "SetSizeType", size_type)
        apply("rolling_resistance", "SetRollingResistance", rolling_resistance)
        apply("internal_friction", "SetInternalFriction", internal_friction)
        apply("number_of_corners", "SetNumberOfCorners", number_of_corners)
        apply("horizontal_aspect_ratio", "SetHorizontalAspectRatio", horizontal_aspect_ratio)
        apply("vertical_aspect_ratio", "SetVerticalAspectRatio", vertical_aspect_ratio)
        apply("enable_random_angle", "SetEnableRandomAngle", enable_random_angle)
        if random_angles_half_range is not None:
            particle.SetRandomAnglesHalfRange(list(random_angles_half_range), "dega")
            applied["random_angles_half_range"] = list(random_angles_half_range)
    except ToolError:
        raise

    if not applied:
        raise ToolError("Nothing to change: supply at least one particle property.")

    record_command(ctx, f"SET PARTICLE {particle_id} {sorted(applied)}")
    return envelope(
        session,
        message="Particle properties updated.",
        particle_id=particle_id,
        applied=applied,
        shape=particle.GetShape(),
    )


async def rocky_set_size_distribution(
    ctx: Context,
    particle_id: str,
    sizes: list[float],
    cumulative_percentages: list[float] | None = None,
    size_type: str | None = None,
    unit: str = "m",
) -> dict[str, Any]:
    """Set the size distribution of a particle.

    The distribution is a list of sieve sizes with the cumulative percentage
    of the material that is finer than each size. This is how a real
    granular material is described.

    Parameters
    ----------
    particle_id : str
        Identifier of the particle.
    sizes : list[float]
        Sieve sizes, largest first.
    cumulative_percentages : list[float] | None, default: None
        Cumulative percentage finer than each size, in the same order as
        ``sizes``. When omitted, an even distribution is used.
    size_type : str | None, default: None
        Size type, for example ``"sieve"`` or ``"equivalent_diameter"``.
    unit : str, default: "m"
        Unit of the sieve sizes.

    """
    session = get_session(ctx)
    particle = _resolve(session, particle_id, "particle")

    if len(sizes) < 2:
        raise ToolError("A size distribution needs at least two sieve sizes.")
    if cumulative_percentages is not None and len(cumulative_percentages) != len(sizes):
        raise ToolError(
            "sizes and cumulative_percentages must have the same length "
            f"({len(sizes)} != {len(cumulative_percentages)})."
        )

    try:
        distribution = particle.GetSizeDistributionList()
    except Exception as exc:
        raise ToolError(f"Could not read the size distribution: {exc}") from exc

    try:
        if size_type is not None:
            distribution.SetSizeType(size_type)
        for _ in range(len(sizes)):
            distribution.New()
        for index, size in enumerate(sizes):
            entry = distribution[index]
            entry.SetSize(size, unit)
            if cumulative_percentages is not None:
                entry.SetCumulativePercentage(cumulative_percentages[index])
            else:
                entry.SetCumulativePercentage(100.0 * (index + 1) / len(sizes))
    except Exception as exc:
        raise ToolError(f"Could not set the size distribution: {exc}") from exc

    record_command(ctx, f"SET SIZE DISTRIBUTION {particle_id} {len(sizes)} entries")
    return envelope(
        session,
        message=f"Set a size distribution with {len(sizes)} entries.",
        particle_id=particle_id,
        sizes=list(sizes),
        cumulative_percentages=list(cumulative_percentages or []),
        size_type=size_type,
    )


async def rocky_set_inlet_properties(
    ctx: Context,
    inlet_id: str,
    mass_flow_rate: float | None = None,
    unit: str = "t/h",
    target_normal_velocity: float | None = None,
    use_target_normal_velocity: bool | None = None,
    start_time: float | None = None,
    stop_time: float | None = None,
    injection_duration: float | None = None,
    temperature: float | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    """Set the properties of a particle inlet.

    Parameters
    ----------
    inlet_id : str
        Identifier of the inlet.
    mass_flow_rate : float | None, default: None
        Mass flow rate of the injected material.
    unit : str, default: "t/h"
        Unit of the mass flow rate.
    target_normal_velocity : float | None, default: None
        Velocity injected along the surface normal, in m/s.
    use_target_normal_velocity : bool | None, default: None
        Whether the target normal velocity is applied.
    start_time : float | None, default: None
        Time at which the injection starts.
    stop_time : float | None, default: None
        Time at which the injection stops.
    injection_duration : float | None, default: None
        Duration of the injection.
    temperature : float | None, default: None
        Temperature of the injected material.
    name : str | None, default: None
        New name of the inlet.

    """
    session = get_session(ctx)
    inlet = _resolve(session, inlet_id, "inlet")
    applied: dict[str, Any] = {}

    try:
        if mass_flow_rate is not None:
            properties = inlet.GetInputPropertiesList()
            if not properties:
                raise ToolError("The inlet exposes no input properties.")
            properties[0].SetMassFlowRate(mass_flow_rate, unit)
            applied["mass_flow_rate"] = mass_flow_rate
        if temperature is not None:
            properties = inlet.GetInputPropertiesList()
            if not properties:
                raise ToolError("The inlet exposes no input properties.")
            properties[0].SetTemperature(temperature, "degC")
            applied["temperature"] = temperature
        if target_normal_velocity is not None:
            inlet.SetTargetNormalVelocity(target_normal_velocity, "m/s")
            applied["target_normal_velocity"] = target_normal_velocity
        if use_target_normal_velocity is not None:
            inlet.SetUseTargetNormalVelocity(use_target_normal_velocity)
            applied["use_target_normal_velocity"] = use_target_normal_velocity
        if start_time is not None:
            inlet.SetStartTime(start_time, "s")
            applied["start_time"] = start_time
        if stop_time is not None:
            inlet.SetStopTime(stop_time, "s")
            applied["stop_time"] = stop_time
        if injection_duration is not None:
            inlet.SetInjectionDuration(injection_duration, "s")
            applied["injection_duration"] = injection_duration
        if name is not None:
            inlet.SetName(name)
            applied["name"] = name
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError(f"Could not set the inlet properties: {exc}") from exc

    if not applied:
        raise ToolError("Nothing to change: supply at least one inlet property.")

    record_command(ctx, f"SET INLET {inlet_id} {sorted(applied)}")
    return envelope(
        session, message="Inlet properties updated.", inlet_id=inlet_id, applied=applied
    )


async def rocky_create_conveyor(
    ctx: Context,
    kind: str = "receiving",
    name: str | None = None,
    belt_speed: float | None = None,
    belt_width: float | None = None,
    length: float | None = None,
    temperature: float | None = None,
    thermal_boundary_condition_type: str | None = None,
    unit: str = "m",
) -> dict[str, Any]:
    """Create a feed or receiving conveyor.

    Parameters
    ----------
    kind : str, default: "receiving"
        Either ``"receiving"`` or ``"feed"``.
    name : str | None, default: None
        Name of the conveyor.
    belt_speed : float | None, default: None
        Belt speed in m/s.
    belt_width : float | None, default: None
        Belt width in m.
    length : float | None, default: None
        Length of the conveyor in m.
    temperature : float | None, default: None
        Belt temperature.
    thermal_boundary_condition_type : str | None, default: None
        Thermal boundary condition type of the belt.
    unit : str, default: "m"
        Unit of the length values.

    """
    session = get_session(ctx)
    study = require_study(session)
    kind = kind.strip().lower()
    if kind not in ("feed", "receiving"):
        raise ToolError(f"Unknown conveyor kind {kind!r}. Expected 'feed' or 'receiving'.")

    try:
        if kind == "feed":
            conveyor = study.CreateFeedConveyor()
        else:
            conveyor = study.CreateReceivingConveyor()
    except Exception as exc:
        raise ToolError(f"Could not create the conveyor: {exc}") from exc

    try:
        if name:
            conveyor.SetName(name)
        if belt_speed is not None:
            conveyor.SetBeltSpeed(belt_speed, "m/s")
        if belt_width is not None:
            conveyor.SetBeltWidth(belt_width, unit)
        if length is not None:
            conveyor.SetLength(length, unit)
        if temperature is not None:
            conveyor.SetTemperature(temperature, "degC")
        if thermal_boundary_condition_type is not None:
            conveyor.SetThermalBoundaryConditionType(thermal_boundary_condition_type)
    except Exception as exc:
        raise ToolError(f"Could not configure the conveyor: {exc}") from exc

    ident = session.registry.add("conveyor", conveyor, label=name or f"{kind} conveyor")
    record_command(ctx, f"CREATE CONVEYOR {kind}")
    return envelope(
        session,
        message=f"Created a {kind} conveyor.",
        conveyor_id=ident,
        kind=kind,
        name=getattr(conveyor, "GetName", lambda: name or "")(),
    )


def register(mcp: Any) -> None:
    """Register the setup tools on the MCP server."""
    mcp.tool(tags={SET_SETUP})(rocky_import_wall)
    mcp.tool(tags={SET_SETUP})(rocky_set_wall_properties)
    mcp.tool(tags={SET_SETUP})(rocky_create_surface)
    mcp.tool(tags={SET_SETUP})(rocky_set_surface_properties)
    mcp.tool(tags={SET_SETUP})(rocky_create_particle)
    mcp.tool(tags={SET_SETUP})(rocky_set_particle_properties)
    mcp.tool(tags={SET_SETUP})(rocky_set_size_distribution)
    mcp.tool(tags={SET_SETUP})(rocky_create_inlet)
    mcp.tool(tags={SET_SETUP})(rocky_set_inlet_properties)
    mcp.tool(tags={SET_SETUP})(rocky_create_outlet)
    mcp.tool(tags={SET_SETUP})(rocky_create_conveyor)
    mcp.tool(tags={SET_SETUP})(rocky_set_domain)
    mcp.tool(tags={SET_SETUP})(rocky_set_simulation_settings)
    mcp.tool(tags={SET_SETUP})(rocky_set_motion)
