"""In-memory mock of the Ansys Rocky application.

This module implements the subset of the Rocky API used by the MCP server.
It is a *simulator*, not a DEM solver: it models the bookkeeping of a Rocky
study (project, study, particles, surfaces, inlets, outlets, selections,
domain and solver settings) and produces plausible, physically-consistent
time series for mass flow, particle count and velocity.

Every response produced through this backend is tagged with
``backend="mock"`` and ``simulated=true`` so that simulated numbers can never
be mistaken for a real Rocky run.
"""

from __future__ import annotations

import json
import math
import threading
from pathlib import Path
from typing import Any

from ansys_rocky_mcp.backends.base import BackendStatus, RockyBackend
from ansys_rocky_mcp.backends.mock_entities import (
    MockConveyor,
    MockEulerianStatistics,
    MockFilterProcess,
    MockGeometryCollection,
    MockGeometryGridFunction,
    MockInletsOutletsCollection,
    MockMaterialCollection,
    MockMaterialsInteractionCollection,
    MockParticleCollection,
    MockParticleInletPropertiesList,
    MockPhysics,
    MockSizeDistributionList,
    MockSphSettings,
    MockTimeSet,
)

__all__ = ["MockBackend", "MockRockyApplication"]

#: Bulk density of a typical granular bed (kg/m3).
BULK_DENSITY = 1600.0

#: Density of the solid particles (kg/m3).
PARTICLE_DENSITY = 2500.0

#: Default sieve size of a particle (m).
DEFAULT_SIEVE_SIZE = 0.05

#: Default inlet radius (m).
DEFAULT_INLET_RADIUS = 0.3

#: Default domain extent along X (m).
DEFAULT_DOMAIN_LENGTH = 10.0

#: Particle property grid functions the Rocky scripts read.
PARTICLE_PROPERTY_GRID_FUNCTIONS = ("Particle Group", "Particle Mass", "Particle Size")

#: Grid functions the mock exposes on a geometry (wall).
GEOMETRY_GRID_FUNCTIONS = (
    "Coordinate : Nodal : X",
    "Coordinate : Nodal : Y",
    "Coordinate : Nodal : Z",
    "Force : Cell : X",
    "Force : Cell : Y",
    "Force : Cell : Z",
)

#: Default simulation duration (s).
DEFAULT_DURATION = 2.0

_LENGTH_TO_M = {"m": 1.0, "cm": 0.01, "mm": 0.001, "km": 1000.0}
_MASS_FLOW_TO_KG_S = {"kg/s": 1.0, "t/h": 1.0 / 3.6, "kg/h": 1.0 / 3600.0}
_VELOCITY_TO_M_S = {"m/s": 1.0, "km/h": 1.0 / 3.6, "mm/s": 0.001}


def _length_to_m(value: float, unit: str | None) -> float:
    """Convert a length to meters."""
    if unit is None:
        return float(value)
    try:
        return float(value) * _LENGTH_TO_M[unit]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported length unit {unit!r}. Expected one of {sorted(_LENGTH_TO_M)}."
        ) from exc


def _mass_flow_to_kg_s(value: float, unit: str | None) -> float:
    """Convert a mass flow rate to kilograms per second."""
    if unit is None:
        return float(value) / 3.6  # Rocky's default mass-flow unit is t/h.
    try:
        return float(value) * _MASS_FLOW_TO_KG_S[unit]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported mass-flow unit {unit!r}. Expected one of {sorted(_MASS_FLOW_TO_KG_S)}."
        ) from exc


def _velocity_to_m_s(value: float, unit: str | None) -> float:
    """Convert a velocity to meters per second."""
    if unit is None:
        return float(value)
    try:
        return float(value) * _VELOCITY_TO_M_S[unit]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported velocity unit {unit!r}. Expected one of {sorted(_VELOCITY_TO_M_S)}."
        ) from exc


def _as_sequence(value: Any, count: int = 3) -> tuple[float, ...]:
    """Normalize a scalar-sequence argument into a tuple of ``count`` floats."""
    if isinstance(value, (list, tuple)):
        items = list(value)
    else:
        items = [value]
    if len(items) == 1 and count > 1:
        items = items * count
    if len(items) != count:
        raise ValueError(f"Expected {count} values, got {len(items)}.")
    return tuple(float(item) for item in items)


class _VectorMixin:
    """Shared center handling for surfaces and selection processes."""

    def _init_center(self) -> None:
        self._center: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def SetCenter(self, *args: Any, unit: str | None = None, **kwargs: Any) -> None:
        """Set the center, accepting either a sequence or three scalars."""
        if args and kwargs:
            raise TypeError("Pass the center either positionally or as 'values'.")
        values = kwargs.pop("values", None)
        if values is None:
            values = args[0] if len(args) == 1 else args
        x, y, z = _as_sequence(values)
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._center = (x * factor, y * factor, z * factor)

    def GetCenter(self, unit: str | None = None) -> list[float]:
        """Return the center in the requested unit."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [component * factor for component in self._center]


class MockGridFunction:
    """Stand-in for a Rocky grid function such as ``Velocity : Translational : Absolute``."""

    def __init__(self, study: MockStudy, name: str) -> None:
        """Initialize the grid function bound to a study."""
        self._study = study
        self._name = name
        self._array_cache: dict[float, Any] = {}

    def GetName(self) -> str:
        """Return the grid function name."""
        return self._name

    def GetArray(self, time_step: Any = "current", **kwargs: Any) -> Any:
        """Return the per-particle values of the grid function.

        The upstream grid function returns a NumPy array with one row per
        particle, which is what the Rocky export scripts write to CSV. The
        result is cached per time step because the export scripts read it
        once per particle.
        """
        import numpy as np

        time = self._study._resolve_time(time_step)
        cache_key = round(time, 9)
        cached = self._array_cache.get(cache_key)
        if cached is not None:
            return cached

        count = int(self._study._particle_count(time))
        if self._name in PARTICLE_PROPERTY_GRID_FUNCTIONS:
            array = self._study._particle_property_array(self._name, time, count)
        else:
            maximum = self._value(time, "max")
            minimum = self._value(time, "min")
            rows = []
            for index in range(count):
                fraction = 0.5 + 0.5 * math.sin(index * 0.7 + time)
                rows.append([minimum + (maximum - minimum) * fraction])
            array = np.array(rows, dtype=float) if rows else np.zeros((0, 1))
        self._array_cache[cache_key] = array
        return array

    def _value(self, time_step: Any, kind: str) -> float:
        time = self._study._resolve_time(time_step)
        velocity = self._study._derived()["velocity"]
        period = max(self._study._derived()["transit"] / 3.0, 0.5)
        ramp = min(1.0, time / max(0.1 * self._study._derived()["transit"], 1e-9))
        oscillation = 1.0 + 0.12 * math.sin(2.0 * math.pi * time / period)
        magnitude = velocity * oscillation * ramp
        if kind == "max":
            return magnitude
        return magnitude * 0.05

    def GetMax(self, unit: str | None = None, time_step: Any = "current") -> float:
        """Return the maximum value of the grid function at a time step."""
        return _velocity_to_m_s(self._value(time_step, "max"), unit)

    def GetMin(self, unit: str | None = None, time_step: Any = "current") -> float:
        """Return the minimum value of the grid function at a time step."""
        return _velocity_to_m_s(self._value(time_step, "min"), unit)

    def GetAverage(self, unit: str | None = None, time_step: Any = "current") -> float:
        """Return the average value of the grid function at a time step."""
        value = (self._value(time_step, "max") + self._value(time_step, "min")) / 2.0
        return _velocity_to_m_s(value, unit)


class MockParticlesProcess:
    """Stand-in for the ``Particles`` output object returned by ``study.GetParticles()``."""

    GRID_FUNCTION_NAMES = (
        "Velocity : Translational : Absolute",
        "Velocity : Translational : X",
        "Velocity : Translational : Y",
        "Velocity : Translational : Z",
        "Solid Fraction",
        "Total Mass",
        "Particle Group",
        "Particle Mass",
        "Particle Size",
    )

    def __init__(self, study: MockStudy) -> None:
        """Initialize the process bound to a study."""
        self._study = study
        self._grid_functions: dict[str, MockGridFunction] = {}

    def GetNumpyCurve(self, curve_name: str, unit: str | None = None) -> tuple[Any, Any]:
        """Return ``(times, values)`` for a named curve."""
        times, values, base_unit, default_unit = self._study._curve_data(curve_name)
        if base_unit is not None:
            table = _MASS_FLOW_TO_KG_S if base_unit == "kg/s" else _VELOCITY_TO_M_S
            target = unit or default_unit
            if target not in table:
                raise ValueError(
                    f"Unsupported unit {target!r} for the curve {curve_name!r}. "
                    f"Expected one of {sorted(table)}."
                )
            factor = 1.0 / table[target]
            values = [value * factor for value in values]
        return times, values

    def GetCurve(self, curve_name: str, **kwargs: Any) -> tuple[Any, Any]:
        """Return ``(times, values)`` for a named curve."""
        return self.GetNumpyCurve(curve_name)

    def GetGridFunction(
        self,
        grid_function_name: str,
        simulation_name: str | None = None,
        translated: bool = False,
    ) -> MockGridFunction:
        """Return a grid function object.

        The same object is returned for the same name, mirroring the upstream
        behaviour where the object is a proxy to a shared model.
        """
        grid_function = self._grid_functions.get(grid_function_name)
        if grid_function is None:
            grid_function = MockGridFunction(self._study, grid_function_name)
            self._grid_functions[grid_function_name] = grid_function
        return grid_function

    def GetGridFunctionNames(
        self, translated: bool = False, context: str | None = None
    ) -> list[str]:
        """Return the available grid function names."""
        return list(self.GRID_FUNCTION_NAMES)

    def GetNumberOfParticles(self, time_step: Any = "current") -> int:
        """Return the number of particles at a time step."""
        time = self._study._resolve_time(time_step)
        return int(self._study._particle_count(time))

    def GetNumberOfNodes(self, time_step: Any = "current") -> int:
        """Return the number of particles at a time step."""
        return self.GetNumberOfParticles(time_step)


class MockParticle:
    """Stand-in for a Rocky particle definition."""

    def __init__(self, name: str = "Particle") -> None:
        """Initialize the particle."""
        self._name = name
        self._shape = "sphere"
        self._size_type = "sieve"
        self._minimum_size = DEFAULT_SIEVE_SIZE
        self._material: Any = None
        self._rolling_resistance = 0.0
        self._number_of_corners = 0
        self._horizontal_aspect_ratio = 1.0
        self._vertical_aspect_ratio = 1.0
        self._enable_random_angle = False
        self._random_angles_half_range = (0.0, 0.0, 0.0)
        self._size_distribution = MockSizeDistributionList()
        self._internal_friction = 0.5
        self._restitution = 0.2

    def GetName(self) -> str:
        """Return the particle name."""
        return self._name

    def GetClassName(self) -> str:
        """Return the Rocky class name of the particle."""
        return "RAParticle"

    def SetName(self, value: str) -> None:
        """Set the particle name."""
        self._name = value

    def GetShape(self) -> str:
        """Return the particle shape."""
        return self._shape

    def SetShape(self, value: str) -> None:
        """Set the particle shape."""
        self._shape = value

    def GetValidShapeValues(self) -> list[str]:
        """Return the supported particle shapes."""
        return ["sphere", "sphero_cylinder", "polyhedron", "cylinder", "truncated_cone"]

    def GetSizeType(self) -> str:
        """Return the particle size type."""
        return self._size_type

    def SetSizeType(self, value: str) -> None:
        """Set the particle size type."""
        self._size_type = value

    def GetValidSizeTypeValues(self) -> list[str]:
        """Return the supported particle size types."""
        return ["sieve", "equivalent_diameter", "custom"]

    def GetMinimumSize(self, unit: str | None = None) -> float:
        """Return the sieve size in the requested unit."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return self._minimum_size * factor

    def SetMinimumSize(self, value: float, unit: str | None = None) -> None:
        """Set the sieve size."""
        self._minimum_size = _length_to_m(value, unit)

    def GetMaterial(self) -> Any:
        """Return the material assigned to the particle."""
        return self._material

    def SetMaterial(self, value: Any) -> None:
        """Assign a material to the particle."""
        self._material = value

    def GetRollingResistance(self) -> float:
        """Return the rolling resistance."""
        return self._rolling_resistance

    def SetRollingResistance(self, value: float) -> None:
        """Set the rolling resistance."""
        self._rolling_resistance = float(value)

    def GetNumberOfCorners(self) -> int:
        """Return the number of corners of a polyhedron."""
        return self._number_of_corners

    def SetNumberOfCorners(self, value: int) -> None:
        """Set the number of corners of a polyhedron."""
        self._number_of_corners = int(value)

    def GetHorizontalAspectRatio(self) -> float:
        """Return the horizontal aspect ratio."""
        return self._horizontal_aspect_ratio

    def SetHorizontalAspectRatio(self, value: float) -> None:
        """Set the horizontal aspect ratio."""
        self._horizontal_aspect_ratio = float(value)

    def GetVerticalAspectRatio(self) -> float:
        """Return the vertical aspect ratio."""
        return self._vertical_aspect_ratio

    def SetVerticalAspectRatio(self, value: float) -> None:
        """Set the vertical aspect ratio."""
        self._vertical_aspect_ratio = float(value)

    def GetEnableRandomAngle(self) -> bool:
        """Return whether random orientation angles are enabled."""
        return self._enable_random_angle

    def SetEnableRandomAngle(self, value: bool) -> None:
        """Enable or disable random orientation angles."""
        self._enable_random_angle = bool(value)

    def EnableRandomOrientation(self) -> None:
        """Enable random orientation angles."""
        self._enable_random_angle = True

    def DisableRandomOrientation(self) -> None:
        """Disable random orientation angles."""
        self._enable_random_angle = False

    def GetRandomAnglesHalfRange(self, unit: str | None = None) -> list[float]:
        """Return the random angle half range."""
        return list(self._random_angles_half_range)

    def SetRandomAnglesHalfRange(self, values: Any, unit: str | None = None) -> None:
        """Set the random angle half range."""
        self._random_angles_half_range = _as_sequence(values)

    def GetSizeDistributionList(self) -> MockSizeDistributionList:
        """Return the size distribution list of the particle."""
        return self._size_distribution

    def GetInternalFriction(self) -> float:
        """Return the internal friction of the particle."""
        return self._internal_friction

    def SetInternalFriction(self, value: float) -> None:
        """Set the internal friction of the particle."""
        self._internal_friction = float(value)


class MockParticleInletProperties:
    """Stand-in for a particle inlet property set."""

    def __init__(self, particle: MockParticle | None = None) -> None:
        """Initialize the properties for a particle."""
        self._particle = particle
        self._mass_flow_tph = 0.0
        self._temperature = 20.0

    def GetParticle(self) -> MockParticle | None:
        """Return the particle bound to these properties."""
        return self._particle

    def SetParticle(self, value: Any) -> None:
        """Bind a particle to these properties."""
        self._particle = value

    def GetAvailableParticles(self) -> list[str]:
        """Return the particles that can be bound to these properties."""
        return []

    def GetTemperature(self, unit: str | None = None) -> float:
        """Return the inlet temperature."""
        return self._temperature

    def SetTemperature(self, value: float, unit: str | None = None) -> None:
        """Set the inlet temperature."""
        self._temperature = float(value)

    def GetMassFlowRate(self, unit: str | None = None) -> float:
        """Return the mass flow rate in the requested unit."""
        kg_s = self._mass_flow_tph / 3.6
        if unit in (None, "t/h"):
            return kg_s * 3.6
        try:
            return kg_s / _MASS_FLOW_TO_KG_S[unit]
        except KeyError as exc:
            raise ValueError(f"Unsupported mass-flow unit {unit!r}.") from exc

    def SetMassFlowRate(self, value: float, unit: str | None = None) -> None:
        """Set the mass flow rate."""
        self._mass_flow_tph = _mass_flow_to_kg_s(value, unit) * 3.6


class MockParticleInlet:
    """Stand-in for a Rocky particle inlet."""

    def __init__(self, entry_point: Any = None, particle: MockParticle | None = None) -> None:
        """Initialize the inlet."""
        self._entry_point = entry_point
        self._particle = particle
        self._name = "Particle Inlet"
        self._properties = MockParticleInletPropertiesList()
        if particle is not None:
            entry = self._properties.New()
            entry.SetParticle(particle)
        self._injection_duration = 0.0
        self._start_time = 0.0
        self._stop_time = 0.0
        self._use_target_normal_velocity = False
        self._target_normal_velocity = 0.0

    def GetName(self) -> str:
        """Return the inlet name."""
        return self._name

    def GetClassName(self) -> str:
        """Return the Rocky class name of the inlet."""
        return "RAParticleInlet"

    def SetName(self, value: str) -> None:
        """Set the inlet name."""
        self._name = value

    def GetEntryPoint(self) -> Any:
        """Return the entry point (surface) of the inlet."""
        return self._entry_point

    def SetEntryPoint(self, value: Any) -> None:
        """Set the entry point (surface) of the inlet."""
        self._entry_point = value

    def GetParticle(self) -> MockParticle:
        """Return the particle fed by the inlet."""
        return self._particle

    def GetStartTime(self, unit: str | None = None) -> float:
        """Return the start time of the injection."""
        return self._start_time

    def SetStartTime(self, value: float, unit: str | None = None) -> None:
        """Set the start time of the injection."""
        self._start_time = float(value)

    def GetStopTime(self, unit: str | None = None) -> float:
        """Return the stop time of the injection."""
        return self._stop_time

    def SetStopTime(self, value: float, unit: str | None = None) -> None:
        """Set the stop time of the injection."""
        self._stop_time = float(value)

    def GetUseTargetNormalVelocity(self) -> bool:
        """Return whether a target normal velocity is applied."""
        return self._use_target_normal_velocity

    def SetUseTargetNormalVelocity(self, value: bool) -> None:
        """Enable or disable the target normal velocity."""
        self._use_target_normal_velocity = bool(value)

    def EnableUseTargetNormalVelocity(self) -> None:
        """Enable the target normal velocity."""
        self._use_target_normal_velocity = True

    def DisableUseTargetNormalVelocity(self) -> None:
        """Disable the target normal velocity."""
        self._use_target_normal_velocity = False

    def GetTargetNormalVelocity(self, unit: str | None = None) -> float:
        """Return the target normal velocity."""
        return self._target_normal_velocity

    def SetTargetNormalVelocity(self, value: float, unit: str | None = None) -> None:
        """Set the target normal velocity."""
        self._target_normal_velocity = float(value)

    def GetInputPropertiesList(self) -> MockParticleInletPropertiesList:
        """Return the inlet property list."""
        return self._properties
        return [self._properties]

    def GetInjectionDuration(self, unit: str | None = None) -> float:
        """Return the injection duration."""
        return self._injection_duration

    def SetInjectionDuration(self, value: float, unit: str | None = None) -> None:
        """Set the injection duration."""
        self._injection_duration = _length_to_m(value, unit)


class MockOutlet:
    """Stand-in for a Rocky outlet."""

    def __init__(self, exit_point: Any) -> None:
        """Initialize the outlet."""
        self._exit_point = exit_point
        self._name = "Outlet"

    def GetName(self) -> str:
        """Return the outlet name."""
        return self._name

    def GetClassName(self) -> str:
        """Return the Rocky class name of the outlet."""
        return "RAOutlet"

    def SetName(self, value: str) -> None:
        """Set the outlet name."""
        self._name = value

    def GetExitPoint(self) -> Any:
        """Return the exit point (surface) of the outlet."""
        return self._exit_point


class MockSurface(_VectorMixin):
    """Stand-in for a circular or rectangular Rocky surface."""

    def __init__(self, kind: str = "circular") -> None:
        """Initialize the surface."""
        self._init_center()
        self._kind = kind
        self._name = f"{kind.title()} Surface"
        self._max_radius = DEFAULT_INLET_RADIUS
        self._min_radius = 0.0
        self._length = 1.0
        self._width = 1.0
        self._orientation = (0.0, 0.0, 0.0)

    def GetName(self) -> str:
        """Return the surface name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the surface name."""
        self._name = value

    def GetKind(self) -> str:
        """Return the surface kind (``circular`` or ``rectangular``)."""
        return self._kind

    def GetClassName(self) -> str:
        """Return the Rocky class name of the surface."""
        return "RACircularSurface" if self._kind == "circular" else "RARectangularSurface"

    def GetMaxRadius(self, unit: str | None = None) -> float:
        """Return the maximum radius."""
        return self._max_radius / _LENGTH_TO_M.get(unit or "m", 1.0)

    def SetMaxRadius(self, value: float, unit: str | None = None) -> None:
        """Set the maximum radius."""
        self._max_radius = _length_to_m(value, unit)

    def GetMinRadius(self, unit: str | None = None) -> float:
        """Return the minimum radius."""
        return self._min_radius / _LENGTH_TO_M.get(unit or "m", 1.0)

    def SetMinRadius(self, value: float, unit: str | None = None) -> None:
        """Set the minimum radius."""
        self._min_radius = _length_to_m(value, unit)

    def GetLength(self, unit: str | None = None) -> float:
        """Return the length of a rectangular surface."""
        return self._length / _LENGTH_TO_M.get(unit or "m", 1.0)

    def SetLength(self, value: float, unit: str | None = None) -> None:
        """Set the length of a rectangular surface."""
        self._length = _length_to_m(value, unit)

    def GetWidth(self, unit: str | None = None) -> float:
        """Return the width of a rectangular surface."""
        return self._width / _LENGTH_TO_M.get(unit or "m", 1.0)

    def SetWidth(self, value: float, unit: str | None = None) -> None:
        """Set the width of a rectangular surface."""
        self._width = _length_to_m(value, unit)

    def GetOrientation(self) -> list[float]:
        """Return the orientation angles of the surface."""
        return list(self._orientation)

    def SetOrientation(self, values: Any) -> None:
        """Set the orientation angles of the surface."""
        self._orientation = _as_sequence(values)

    def SetOrientationFromAngles(self, angles: Any) -> None:
        """Set the orientation from three angles."""
        self._orientation = _as_sequence(angles)

    def GetOrientationFromAngles(self) -> list[float]:
        """Return the orientation angles."""
        return list(self._orientation)


class MockWall:
    """Stand-in for an imported Rocky wall."""

    def __init__(self, filename: str, name: str) -> None:
        """Initialize the wall."""
        self._filename = filename
        self._name = name
        self._boundary_mass = 0.0
        self._translation = (0.0, 0.0, 0.0)
        self._material = "Default Boundary"
        self._temperature = 20.0
        self._thermal_boundary_condition_type = "prescribed_temperature"
        self._orientation = (0.0, 0.0, 0.0)

    def GetName(self) -> str:
        """Return the wall name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the wall name."""
        self._name = value

    def GetClassName(self) -> str:
        """Return the Rocky class name of the wall."""
        return "RAWall"

    def GetFilename(self) -> str:
        """Return the source file of the wall."""
        return self._filename

    def GetBoundaryMass(self, unit: str | None = None) -> float:
        """Return the boundary mass."""
        return self._boundary_mass

    def SetBoundaryMass(self, value: float, unit: str | None = None) -> None:
        """Set the boundary mass."""
        self._boundary_mass = float(value)

    def GetTranslation(self, unit: str | None = None) -> list[float]:
        """Return the translation of the wall."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._translation]

    def SetTranslation(self, values: Any, unit: str | None = None) -> None:
        """Set the translation of the wall."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._translation = tuple(value * factor for value in _as_sequence(values))

    def GetMaterial(self) -> Any:
        """Return the material assigned to the wall."""
        return self._material

    def SetMaterial(self, value: Any) -> None:
        """Assign a material to the wall."""
        self._material = value

    def GetTemperature(self, unit: str | None = None) -> float:
        """Return the wall temperature."""
        return self._temperature

    def SetTemperature(self, value: float, unit: str | None = None) -> None:
        """Set the wall temperature."""
        self._temperature = float(value)

    def GetThermalBoundaryConditionType(self) -> str:
        """Return the thermal boundary condition type."""
        return self._thermal_boundary_condition_type

    def SetThermalBoundaryConditionType(self, value: str) -> None:
        """Set the thermal boundary condition type."""
        self._thermal_boundary_condition_type = value

    def GetValidThermalBoundaryConditionTypeValues(self) -> list[str]:
        """Return the supported thermal boundary condition types."""
        return ["prescribed_temperature", "adiabatic", "heat_transfer"]

    def GetOrientation(self) -> list[float]:
        """Return the orientation angles of the wall."""
        return list(self._orientation)

    def SetOrientation(self, values: Any) -> None:
        """Set the orientation angles of the wall."""
        self._orientation = _as_sequence(values)

    def SetOrientationFromAngles(self, angles: Any) -> None:
        """Set the orientation from three angles."""
        self._orientation = _as_sequence(angles)

    def GetOrientationFromAngles(self) -> list[float]:
        """Return the orientation angles."""
        return list(self._orientation)

    def GetGridFunctionNames(self) -> list[str]:
        """Return the grid functions available on the geometry."""
        return list(GEOMETRY_GRID_FUNCTIONS)

    def HasGridFunction(self, name: str) -> bool:
        """Return whether the geometry exposes a grid function."""
        return name in GEOMETRY_GRID_FUNCTIONS

    def GetGridFunction(self, name: str) -> MockGeometryGridFunction:
        """Return a grid function of the geometry."""
        if not self.HasGridFunction(name):
            raise KeyError(f"The geometry {self._name!r} has no grid function {name!r}.")
        location = "node" if ": Nodal :" in name else "cell"
        count = self.GetNumberOfNodes() if location == "node" else 20
        return MockGeometryGridFunction(self, name, location, count)

    def GetNumberOfNodes(self, time_step: Any = "current") -> int:
        """Return the number of nodes of the geometry."""
        return 12

    def GetBoundingBox(self) -> Any:
        """Return the bounding box of the geometry."""
        import numpy as np

        return np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])


class MockDomainSettings:
    """Stand-in for Rocky domain settings."""

    def __init__(self) -> None:
        """Initialize the domain."""
        self._use_boundary_limits = True
        self._min = (-DEFAULT_DOMAIN_LENGTH / 2.0, -1.0, -1.0)
        self._max = (DEFAULT_DOMAIN_LENGTH / 2.0, 1.0, 1.0)
        self._domain_type = "rectangular"
        self._periodic_directions = "none"
        self._periodic_at_geometry_limits = False

    def GetUseBoundaryLimits(self) -> bool:
        """Return whether boundary limits are used."""
        return self._use_boundary_limits

    def EnableUseBoundaryLimits(self) -> None:
        """Enable boundary limits."""
        self._use_boundary_limits = True

    def DisableUseBoundaryLimits(self) -> None:
        """Disable boundary limits."""
        self._use_boundary_limits = False

    def GetCoordinateLimitsMinValues(self, unit: str | None = None) -> list[float]:
        """Return the minimum domain coordinates."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._min]

    def SetCoordinateLimitsMinValues(
        self, values: Any, unit: str | None = None, **kwargs: Any
    ) -> None:
        """Set the minimum domain coordinates."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._min = tuple(value * factor for value in _as_sequence(values))

    def GetCoordinateLimitsMaxValues(self, unit: str | None = None) -> list[float]:
        """Return the maximum domain coordinates."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._max]

    def SetCoordinateLimitsMaxValues(
        self, values: Any, unit: str | None = None, **kwargs: Any
    ) -> None:
        """Set the maximum domain coordinates."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._max = tuple(value * factor for value in _as_sequence(values))

    def GetCoordinateLimitsMinMax(self) -> tuple[list[float], list[float]]:
        """Return the ``(min, max)`` domain coordinates."""
        return list(self._min), list(self._max)

    def GetDomainType(self) -> str:
        """Return the domain type."""
        return self._domain_type

    def SetDomainType(self, value: str) -> None:
        """Set the domain type."""
        self._domain_type = value

    def GetCartesianPeriodicDirections(self) -> str:
        """Return the periodic directions."""
        return self._periodic_directions

    def SetCartesianPeriodicDirections(self, value: str) -> None:
        """Set the periodic directions."""
        self._periodic_directions = value

    def GetValidCartesianPeriodicDirectionsValues(self) -> list[str]:
        """Return the supported periodic directions."""
        return ["none", "X", "Y", "Z", "XY", "XZ", "YZ", "XYZ"]

    def GetPeriodicAtGeometryLimits(self) -> bool:
        """Return whether the periodicity follows the geometry limits."""
        return self._periodic_at_geometry_limits

    def SetPeriodicAtGeometryLimits(self, value: bool) -> None:
        """Set whether the periodicity follows the geometry limits."""
        self._periodic_at_geometry_limits = bool(value)

    def EnablePeriodicAtGeometryLimits(self) -> None:
        """Make the periodicity follow the geometry limits."""
        self._periodic_at_geometry_limits = True

    def DisablePeriodicAtGeometryLimits(self) -> None:
        """Stop the periodicity from following the geometry limits."""
        self._periodic_at_geometry_limits = False

    def GetPeriodicLimitsMinCoordinates(self, unit: str | None = None) -> list[float]:
        """Return the minimum periodic coordinates."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._min]

    def SetPeriodicLimitsMinCoordinates(self, values: Any, unit: str | None = None) -> None:
        """Set the minimum periodic coordinates."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._min = tuple(value * factor for value in _as_sequence(values))

    def GetPeriodicLimitsMaxCoordinates(self, unit: str | None = None) -> list[float]:
        """Return the maximum periodic coordinates."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._max]

    def SetPeriodicLimitsMaxCoordinates(self, values: Any, unit: str | None = None) -> None:
        """Set the maximum periodic coordinates."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._max = tuple(value * factor for value in _as_sequence(values))


class MockSimulatorRun:
    """Stand-in for the Rocky solver / simulator run object."""

    def __init__(self) -> None:
        """Initialize the solver."""
        self._duration = DEFAULT_DURATION
        self._time_interval = DEFAULT_DURATION / 20.0
        self._processors = 1
        self._execution_mode = "parallel"
        self._gpu = 0
        self._simulation_target = "CPU"
        self._use_compressed_files = False

    def GetSimulationDuration(self, unit: str | None = None) -> float:
        """Return the simulation duration."""
        return self._duration

    def SetSimulationDuration(self, value: float, unit: str | None = None) -> None:
        """Set the simulation duration."""
        self._duration = float(value)

    def GetTimeInterval(self, unit: str | None = None) -> float:
        """Return the output time interval."""
        return self._time_interval

    def SetTimeInterval(self, value: float, unit: str | None = None) -> None:
        """Set the output time interval."""
        self._time_interval = float(value)

    def SetTimeConfiguration(self, duration: float, time_interval: float) -> None:
        """Set the duration and output interval together."""
        self._duration = float(duration)
        self._time_interval = float(time_interval)

    def GetNumberOfProcessors(self) -> int:
        """Return the number of processors."""
        return self._processors

    def SetNumberOfProcessors(self, value: int | str) -> None:
        """Set the number of processors."""
        self._processors = int(value)

    def GetExecutionMode(self) -> str:
        """Return the execution mode."""
        return self._execution_mode

    def SetExecutionMode(self, value: str) -> None:
        """Set the execution mode."""
        self._execution_mode = value

    def GetValidExecutionModeValues(self) -> list[str]:
        """Return the supported execution modes."""
        return ["parallel", "serial"]

    def GetSimulationTarget(self) -> str:
        """Return the simulation target."""
        return self._simulation_target

    def SetSimulationTarget(self, value: str) -> None:
        """Set the simulation target."""
        self._simulation_target = value

    def GetUseCompressedFiles(self) -> bool:
        """Return whether compressed result files are used."""
        return self._use_compressed_files

    def SetUseCompressedFiles(self, value: bool) -> None:
        """Enable or disable compressed result files."""
        self._use_compressed_files = bool(value)

    def GetTargetGpu(self) -> int:
        """Return the target GPU index."""
        return self._gpu

    def SetTargetGpu(self, value: int) -> None:
        """Set the target GPU index."""
        self._gpu = int(value)

    def GetFixedTimestep(self, unit: str | None = None) -> float:
        """Return the fixed timestep."""
        return 1e-4

    def SetFixedTimestep(self, value: float, unit: str | None = None) -> None:
        """Set the fixed timestep (recorded but not used by the mock)."""

    def GetAvailableStandardOutputProperties(self) -> dict[str, str]:
        """Return the curves the solver can report.

        Upstream this is a static method on the simulator run; the mock
        returns the same mapping so a client can discover curve names
        instead of guessing them.
        """
        return {
            "Particles Count": "Number of particles in the domain",
            "Particles Mass Flow In": "Mass flow rate entering the domain",
            "Particles Mass Flow Out": "Mass flow rate leaving the domain",
            "Total Mass": "Total particle mass in the domain",
            "Kinetic Energy": "Kinetic energy of the particles",
        }

    def GetStandardOutputPropertiesData(self) -> dict:
        """Return the standard output property configuration."""
        return {}

    def GetModulesOutputPropertiesData(self) -> dict:
        """Return the module output property configuration."""
        return {}


class MockMotionFrame:
    """Stand-in for a Rocky motion frame."""

    def __init__(self) -> None:
        """Initialize the frame."""
        self._motions: list[dict[str, Any]] = []
        self._applied_to: list[str] = []
        self._name = "Motion Frame"
        self._relative_position = (0.0, 0.0, 0.0)

    def GetName(self) -> str:
        """Return the motion frame name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the motion frame name."""
        self._name = value

    def GetRelativePosition(self, unit: str | None = None) -> list[float]:
        """Return the relative position of the frame."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._relative_position]

    def SetRelativePosition(self, values: Any, unit: str | None = None) -> None:
        """Set the relative position of the frame."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._relative_position = tuple(value * factor for value in _as_sequence(values))

    def AddRotationMotion(
        self,
        start_time: Any = (0.0, "s"),
        stop_time: Any = (1000.0, "s"),
        angular_velocity: Any = ((0.0, 0.0, 0.0), "rad/s"),
        angular_acceleration: Any = ((0.0, 0.0, 0.0), "rad/s2"),
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Add a rotation motion to the frame."""
        motion = {
            "kind": "rotation",
            "start_time": list(start_time) if isinstance(start_time, tuple) else start_time,
            "stop_time": list(stop_time) if isinstance(stop_time, tuple) else stop_time,
            "angular_velocity": list(angular_velocity),
            "angular_acceleration": list(angular_acceleration),
        }
        self._motions.append(motion)
        return motion

    def AddTranslationMotion(
        self,
        start_time: Any = (0.0, "s"),
        stop_time: Any = (1000.0, "s"),
        velocity: Any = ((0.0, 0.0, 0.0), "m/s"),
        acceleration: Any = ((0.0, 0.0, 0.0), "m/s2"),
        define_as: str = "fixed_velocity",
        final_velocity: Any = ((0.0, 0.0, 0.0), "m/s"),
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Add a translation motion to the frame."""
        motion = {
            "kind": "translation",
            "start_time": list(start_time) if isinstance(start_time, tuple) else start_time,
            "stop_time": list(stop_time) if isinstance(stop_time, tuple) else stop_time,
            "velocity": list(velocity),
            "acceleration": list(acceleration),
            "define_as": define_as,
            "final_velocity": list(final_velocity),
        }
        self._motions.append(motion)
        return motion

    def ApplyTo(self, obj: Any) -> None:
        """Apply the frame to an object."""
        name = getattr(obj, "GetName", lambda: str(obj))()
        self._applied_to.append(name)

    def GetMotions(self) -> list[dict[str, Any]]:
        """Return the motions defined in the frame."""
        return list(self._motions)

    def GetAppliedTo(self) -> list[str]:
        """Return the names of the objects the frame was applied to."""
        return list(self._applied_to)


class MockMotionFrameSource:
    """Stand-in for the Rocky motion frame source."""

    def __init__(self) -> None:
        """Initialize the source."""
        self._frames: list[MockMotionFrame] = []

    def NewFrame(self) -> MockMotionFrame:
        """Create a new motion frame."""
        frame = MockMotionFrame()
        self._frames.append(frame)
        return frame


class MockSelectionProcess(_VectorMixin):
    """Base class for selection processes such as cylinders and cubes."""

    def __init__(self, name: str) -> None:
        """Initialize the selection."""
        self._init_center()
        self._name = name
        self._size = (1.0, 1.0, 1.0)
        self._final_angle = 360.0
        self._rotation = (0.0, 0.0, 0.0)

    def GetName(self) -> str:
        """Return the process name."""
        return self._name

    def GetClassName(self) -> str:
        """Return the Rocky class name of the selection."""
        return "RACylinderProcess" if isinstance(self, MockCylinderProcess) else "RACubeProcess"

    def SetName(self, value: str) -> None:
        """Set the process name."""
        self._name = value

    def GetSize(self, unit: str | None = None) -> list[float]:
        """Return the size of the selection."""
        factor = 1.0 / _LENGTH_TO_M.get(unit or "m", 1.0)
        return [value * factor for value in self._size]

    def SetSize(self, x: float, y: float, z: float, unit: str | None = None) -> None:
        """Set the size of the selection."""
        factor = _LENGTH_TO_M.get(unit or "m", 1.0)
        self._size = (x * factor, y * factor, z * factor)

    def SetRotation(self, x: float, y: float, z: float, unit: str | None = None) -> None:
        """Set the rotation of the selection."""
        self._rotation = (x, y, z)

    def GetRotation(self, unit: str | None = None) -> list[float]:
        """Return the rotation of the selection."""
        return list(self._rotation)

    def GetNumpyCurve(self, curve_name: str, unit: str | None = None) -> tuple[Any, Any]:
        """Return the curve restricted to the selection."""
        study = self._study
        times, values, base_unit, default_unit = study._curve_data(curve_name)
        if base_unit is not None:
            table = _MASS_FLOW_TO_KG_S if base_unit == "kg/s" else _VELOCITY_TO_M_S
            target = unit or default_unit
            if target not in table:
                raise ValueError(
                    f"Unsupported unit {target!r} for the curve {curve_name!r}. "
                    f"Expected one of {sorted(table)}."
                )
            factor = 1.0 / table[target]
            values = [value * factor for value in values]
        fraction = self._fraction()
        return times, [value * fraction for value in values]

    def GetCurve(self, curve_name: str, **kwargs: Any) -> tuple[Any, Any]:
        """Return the curve restricted to the selection."""
        return self.GetNumpyCurve(curve_name)

    def GetNumberOfParticles(self, time_step: Any = "current") -> int:
        """Return the number of particles inside the selection."""
        study = self._study
        time = study._resolve_time(time_step)
        return int(study._particle_count(time) * self._fraction())

    def RemoveProcess(self) -> None:
        """Remove the process from the project."""
        if self._study is not None:
            self._study._remove_selection(self)

    def _fraction(self) -> float:
        """Return the fraction of the domain covered by the selection."""
        study = self._study
        domain = study._domain
        min_corner, max_corner = domain.GetCoordinateLimitsMinMax()
        domain_volume = 1.0
        for low, high in zip(min_corner, max_corner, strict=False):
            domain_volume *= max(high - low, 1e-9)
        selection_volume = 1.0
        for extent in self._size:
            selection_volume *= max(extent, 1e-9)
        return min(selection_volume / domain_volume, 1.0)


class MockUserProcessCollection:
    """Stand-in for the Rocky user process collection."""

    def __init__(self, study: MockStudy) -> None:
        """Initialize the collection."""
        self._study = study

    def GetProcessNames(self) -> list[str]:
        """Return the names of all user processes."""
        return [process.GetName() for process in self._study._selections]

    def GetCylinderProcessNames(self) -> list[str]:
        """Return the names of the cylinder processes."""
        return [
            process.GetName()
            for process in self._study._selections
            if isinstance(process, MockCylinderProcess)
        ]

    def CreateCylinderProcess(
        self,
        parent: Any = None,
        name: str | None = None,
        center: Any = None,
        size: Any = None,
        rotation: Any = None,
        internal_factor: float | None = None,
        initial_angle: float | None = None,
        final_angle: float | None = None,
        **kwargs: Any,
    ) -> MockCylinderProcess:
        """Create a cylinder selection process."""
        count = len(self._study._selections) + 1
        process = MockCylinderProcess(name or f"Cylinder Selection {count}")
        process._study = self._study
        if center is not None:
            process.SetCenter(center)
        if size is not None:
            sx, sy, sz = _as_sequence(size)
            process.SetSize(sx, sy, sz)
        if rotation is not None:
            rx, ry, rz = _as_sequence(rotation)
            process.SetRotation(rx, ry, rz)
        if final_angle is not None:
            process.SetFinalAngle(final_angle)
        self._study._selections.append(process)
        return process

    def CreateCubeProcess(
        self,
        parent: Any = None,
        name: str | None = None,
        center: Any = None,
        size: Any = None,
        **kwargs: Any,
    ) -> MockCubeProcess:
        """Create a cube selection process."""
        process = MockCubeProcess(name or f"Cube Selection {len(self._study._selections) + 1}")
        process._study = self._study
        if center is not None:
            values = _as_sequence(center)
            process.SetCenter(values[0], values[1], values[2])
        if size is not None:
            values = _as_sequence(size)
            process.SetSize(values[0], values[1], values[2])
        self._study._selections.append(process)
        return process

    def CreatePropertyProcess(
        self, parent: Any = None, name: str | None = None, **kwargs: Any
    ) -> MockFilterProcess:
        """Create a property (filter) process on a parent process."""
        process = MockFilterProcess(parent)
        if name:
            process.SetName(name)
        self._study._filter_processes.append(process)
        return process

    def CreateEulerianStatistics(
        self, parent: Any = None, name: str | None = None, divisions: Any = None, **kwargs: Any
    ) -> MockEulerianStatistics:
        """Create an Eulerian statistics process."""
        process = MockEulerianStatistics(parent, name or "Eulerian Statistics")
        process._study = self._study
        if divisions is not None:
            process.SetDivisions(tuple(int(value) for value in divisions))
        self._study._eulerian_processes.append(process)
        return process

    def GetProcess(self, process_name: str) -> Any:
        """Return a user process by name."""
        for process in self._study._selections:
            if process.GetName() == process_name:
                return process
        for process in self._study._filter_processes:
            if process.GetName() == process_name:
                return process
        raise KeyError(f"No user process named {process_name!r}.")

    def RemoveProcess(self, process: Any) -> None:
        """Remove a user process."""
        name = process if isinstance(process, str) else process.GetName()
        for candidate in list(self._study._selections):
            if candidate.GetName() == name:
                self._study._remove_selection(candidate)


class MockCylinderProcess(MockSelectionProcess):
    """Stand-in for a Rocky cylinder selection process.

    Only cylinders carry a final angle upstream: ``RACylinderProcess`` gets
    ``GetFinalAngle``/``SetFinalAngle`` from the cylinder mixin, while
    ``RACubeProcess`` does not have them.
    """

    def __init__(self, name: str) -> None:
        """Initialize the cylinder selection."""
        super().__init__(name)
        self._study: MockStudy | None = None

    def SetFinalAngle(self, value: float, unit: str | None = None) -> None:
        """Set the final angle of the cylinder."""
        self._final_angle = float(value)

    def GetFinalAngle(self, unit: str | None = None) -> float:
        """Return the final angle of the cylinder."""
        return self._final_angle


class MockCubeProcess(MockSelectionProcess):
    """Stand-in for a Rocky cube selection process."""

    def __init__(self, name: str) -> None:
        """Initialize the cube selection."""
        super().__init__(name)
        self._study: MockStudy | None = None


class MockExportToolkit:
    """Stand-in for the Rocky export toolkit.

    Writes a small placeholder file so that export calls behave like the real
    ones: the target path is created, and a header records what was asked
    for.
    """

    def __init__(self, study: MockStudy) -> None:
        """Initialize the toolkit bound to a study."""
        self._study = study

    def _write(self, path: str, kind: str, payload: dict[str, Any]) -> str:
        target = Path(path)
        if target.parent and str(target.parent) not in ("", "."):
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps({"format": "ansys-rocky-mcp-mock", "kind": kind, **payload}, indent=2),
            encoding="utf-8",
        )
        return str(target)

    def ExportToSTL(
        self,
        stl_filename: str,
        entities: Any,
        time_to_export: Any = None,
        output_unit: str | None = None,
    ) -> None:
        """Export the given entities to an STL file."""
        self._write(
            stl_filename,
            "ExportToSTL",
            {"entities": entities, "time": time_to_export, "unit": output_unit},
        )

    def ExportParticleToStl(
        self,
        stl_filename: str,
        particle: Any,
        time_to_export: Any = None,
        output_unit: str | None = None,
        target_size: float | None = None,
        target_unit: str | None = None,
    ) -> None:
        """Export a particle shape to an STL file."""
        self._write(
            stl_filename,
            "ExportParticleToStl",
            {
                "particle": getattr(particle, "GetName", lambda: str(particle))(),
                "time": time_to_export,
                "unit": output_unit,
                "target_size": target_size,
                "target_unit": target_unit,
            },
        )

    def ExportGeometryLoads(
        self,
        csv_filename: str,
        entities_to_export: Any,
        timestep_to_export: Any = None,
        apply_transformation: bool = True,
        export_forces: bool = False,
    ) -> None:
        """Export the loads acting on the given entities to a CSV file."""
        self._write(
            csv_filename,
            "ExportGeometryLoads",
            {
                "entities": entities_to_export,
                "timestep": timestep_to_export,
                "apply_transformation": apply_transformation,
                "export_forces": export_forces,
            },
        )

    def ExportGeometryLoadsMultiTime(
        self,
        csv_filename: str,
        entities_to_export: Any,
        timesteps_to_export: Any,
        apply_transformation: bool = True,
        export_forces: bool = False,
        show_progress: bool = False,
    ) -> None:
        """Export loads over several time steps to a CSV file."""
        self._write(
            csv_filename,
            "ExportGeometryLoadsMultiTime",
            {
                "entities": entities_to_export,
                "timesteps": timesteps_to_export,
                "apply_transformation": apply_transformation,
                "export_forces": export_forces,
            },
        )

    def ExportFEMForces(
        self,
        csv_filename: str,
        entities_to_export: Any,
        timestep_to_export: Any = None,
        apply_transformation: bool = True,
    ) -> None:
        """Export FEM forces to a CSV file."""
        self._write(
            csv_filename,
            "ExportFEMForces",
            {
                "entities": entities_to_export,
                "timestep": timestep_to_export,
                "apply_transformation": apply_transformation,
            },
        )


class MockStudy:
    """Stand-in for a Rocky study, the container of a DEM simulation."""

    def __init__(self, name: str = "Study 1") -> None:
        """Initialize an empty study."""
        self._name = name
        self._particles: list[MockParticle] = []
        self._surfaces: list[MockSurface] = []
        self._inlets: list[MockParticleInlet] = []
        self._outlets: list[MockOutlet] = []
        self._walls: list[MockWall] = []
        self._selections: list[MockSelectionProcess] = []
        self._filter_processes: list[MockFilterProcess] = []
        self._eulerian_processes: list[MockEulerianStatistics] = []
        self._domain = MockDomainSettings()
        self._solver = MockSimulatorRun()
        self._motion_source = MockMotionFrameSource()
        self._processes = MockUserProcessCollection(self)
        self._particles_process = MockParticlesProcess(self)
        self._physics = MockPhysics()
        self._sph_settings = MockSphSettings()
        self._materials = MockMaterialCollection()
        self._particle_collection = MockParticleCollection()
        self._inlets_outlets = MockInletsOutletsCollection()
        self._conveyors: list[MockConveyor] = []
        self._description = ""
        self._customer_name = ""

        self._simulating = False
        self._elapsed = 0.0
        self._progress = 0.0
        self._has_results = False
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._speed = 8.0

    # ------------------------------------------------------------------
    # Entity creation
    # ------------------------------------------------------------------
    def GetName(self) -> str:
        """Return the study name."""
        return self._name

    def GetClassName(self) -> str:
        """Return the Rocky class name of the study."""
        return "RAStudy"

    def CreateParticle(self) -> MockParticle:
        """Create a particle definition."""
        particle = MockParticle(f"Particle {len(self._particles) + 1}")
        self._particles.append(particle)
        return particle

    def CreateCircularSurface(self) -> MockSurface:
        """Create a circular surface."""
        surface = MockSurface("circular")
        self._surfaces.append(surface)
        return surface

    def CreateRectangularSurface(self) -> MockSurface:
        """Create a rectangular surface."""
        surface = MockSurface("rectangular")
        self._surfaces.append(surface)
        return surface

    def CreateParticleInlet(
        self, entry_point: Any = None, particle: Any = None, **kwargs: Any
    ) -> MockParticleInlet:
        """Create a particle inlet on a surface."""
        if entry_point is None:
            entry_point = kwargs.get("entry_point")
        if particle is None:
            particle = kwargs.get("particle")
        if entry_point is None or particle is None:
            raise ValueError("CreateParticleInlet requires an entry_point and a particle.")
        if not isinstance(entry_point, MockSurface):
            raise TypeError("The entry point of a particle inlet must be a surface.")
        if not isinstance(particle, MockParticle):
            raise TypeError("The particle of a particle inlet must be a particle definition.")
        inlet = MockParticleInlet(entry_point, particle)
        self._inlets.append(inlet)
        return inlet

    def CreateOutlet(self, exit_point: Any = None, **kwargs: Any) -> MockOutlet:
        """Create an outlet on a surface."""
        if exit_point is None:
            exit_point = kwargs.get("exit_point")
        if exit_point is None:
            raise ValueError("CreateOutlet requires an exit point.")
        if not isinstance(exit_point, MockSurface):
            raise TypeError("The exit point of an outlet must be a surface.")
        outlet = MockOutlet(exit_point)
        self._outlets.append(outlet)
        return outlet

    def ImportWall(
        self,
        custom_filename: str,
        import_scale: float = 1.0,
        convert_yz: bool = False,
        custom_name_prefix: str | None = None,
        **kwargs: Any,
    ) -> list[MockWall]:
        """Import a wall geometry."""
        path = Path(custom_filename)
        prefix = custom_name_prefix or path.stem
        wall = MockWall(str(path), f"{prefix}")
        self._walls.append(wall)
        return [wall]

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------
    def GetDomainSettings(self) -> MockDomainSettings:
        """Return the domain settings."""
        return self._domain

    def GetSolver(self) -> MockSimulatorRun:
        """Return the solver."""
        return self._solver

    def GetSimulatorRun(self) -> MockSimulatorRun:
        """Return the simulator run."""
        return self._solver

    def GetMotionFrameSource(self) -> MockMotionFrameSource:
        """Return the motion frame source."""
        return self._motion_source

    def GetParticles(self) -> MockParticlesProcess:
        """Return the particles output object."""
        return self._particles_process

    def GetPhysics(self) -> MockPhysics:
        """Return the physics settings of the study."""
        return self._physics

    def GetSphSettings(self) -> MockSphSettings:
        """Return the SPH settings of the study."""
        return self._sph_settings

    def GetGeometryCollection(self) -> MockGeometryCollection:
        """Return the geometry collection of the study."""
        return MockGeometryCollection(self)

    def _geometry_bounding_box(self) -> Any:
        """Return the bounding box of the geometries of the study."""
        import numpy as np

        if not self._walls:
            return np.zeros((2, 3))
        boxes = [wall.GetBoundingBox() for wall in self._walls]
        return np.array(
            [
                [min(box[0][axis] for box in boxes) for axis in range(3)],
                [max(box[1][axis] for box in boxes) for axis in range(3)],
            ]
        )

    def _remove_wall(self, name: str) -> None:
        """Remove a wall from the study."""
        for wall in list(self._walls):
            if wall.GetName() == name:
                self._walls.remove(wall)
                return
        raise KeyError(f"No geometry named {name!r}.")

    def GetMaterialCollection(self) -> MockMaterialCollection:
        """Return the material collection of the study."""
        return self._materials

    def GetMaterialsInteractionCollection(self) -> MockMaterialsInteractionCollection:
        """Return the materials interaction collection of the study."""
        return self._materials.GetMaterialsInteractionCollection()

    def GetParticleCollection(self) -> MockParticleCollection:
        """Return the particle collection of the study."""
        return self._particle_collection

    def GetInletsOutletsCollection(self) -> MockInletsOutletsCollection:
        """Return the inlets and outlets collection of the study."""
        return self._inlets_outlets

    def GetGeometry(self, geometry_name: str) -> MockWall | None:
        """Return a geometry (wall) by name."""
        for wall in self._walls:
            if wall.GetName() == geometry_name:
                return wall
        return None

    def CreateReceivingConveyor(self) -> MockConveyor:
        """Create a receiving conveyor."""
        conveyor = MockConveyor("receiving")
        self._conveyors.append(conveyor)
        return conveyor

    def CreateFeedConveyor(self) -> MockConveyor:
        """Create a feed conveyor."""
        conveyor = MockConveyor("feed")
        self._conveyors.append(conveyor)
        return conveyor

    def SetName(self, value: str) -> None:
        """Set the study name."""
        self._name = value

    def GetDescription(self) -> str:
        """Return the study description."""
        return self._description

    def SetDescription(self, value: str) -> None:
        """Set the study description."""
        self._description = value

    def GetCustomerName(self) -> str:
        """Return the customer name of the study."""
        return self._customer_name

    def SetCustomerName(self, value: str) -> None:
        """Set the customer name of the study."""
        self._customer_name = value

    def GetExportToolkit(self) -> MockExportToolkit:
        """Return the export toolkit of the study."""
        return MockExportToolkit(self)

    def GetElementNames(self, type_name: str | None = None) -> list[str]:
        """Return the names of the study elements."""
        names: list[str] = []
        if type_name in (None, "Particle"):
            names.extend(particle.GetName() for particle in self._particles)
        if type_name in (None, "Surface"):
            names.extend(surface.GetName() for surface in self._surfaces)
        if type_name in (None, "Inlet"):
            names.extend(inlet.GetName() for inlet in self._inlets)
        if type_name in (None, "Outlet"):
            names.extend(outlet.GetName() for outlet in self._outlets)
        if type_name in (None, "Wall"):
            names.extend(wall.GetName() for wall in self._walls)
        return names

    def GetElement(
        self,
        element_name: str | None = None,
        type_name: str | None = None,
        raise_if_no_found: bool = True,
    ) -> Any:
        """Return a study element by name."""
        candidates: list[Any] = []
        if type_name in (None, "Particle"):
            candidates.extend(self._particles)
        if type_name in (None, "Surface"):
            candidates.extend(self._surfaces)
        if type_name in (None, "Inlet"):
            candidates.extend(self._inlets)
        if type_name in (None, "Outlet"):
            candidates.extend(self._outlets)
        if type_name in (None, "Wall"):
            candidates.extend(self._walls)
        for candidate in candidates:
            if element_name is None or candidate.GetName() == element_name:
                return candidate
        if raise_if_no_found:
            raise KeyError(f"No study element named {element_name!r}.")
        return None

    # ------------------------------------------------------------------
    # Simulation control
    # ------------------------------------------------------------------
    def SetMockSpeed(self, speed: float) -> None:
        """Set the simulated seconds per wall-clock second."""
        self._speed = max(float(speed), 0.1)

    def StartSimulation(
        self,
        skip_summary: bool = False,
        delete_results: bool = False,
        non_blocking: bool = False,
    ) -> bool:
        """Start the simulation."""
        if self._thread is not None and self._thread.is_alive():
            return False
        if delete_results:
            self.DeleteResults()
        self._elapsed = 0.0
        self._progress = 0.0
        self._has_results = False
        self._simulating = True
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run_simulation, daemon=True)
        self._thread.start()
        if not non_blocking:
            self._thread.join()
        return True

    def _run_simulation(self) -> None:
        """Advance the simulated clock."""
        duration = self._solver.GetSimulationDuration()
        wall_seconds = max(0.2, duration / max(self._speed, 0.1))
        steps = 40
        for index in range(steps):
            if self._stop_event.is_set():
                break
            self._stop_event.wait(wall_seconds / steps)
            self._elapsed = duration * (index + 1) / steps
            self._progress = 100.0 * (index + 1) / steps
        if not self._stop_event.is_set():
            self._elapsed = duration
            self._progress = 100.0
            self._has_results = True
        self._simulating = False

    def StopSimulation(self) -> None:
        """Stop a running simulation."""
        self._stop_event.set()

    def IsSimulating(self) -> bool:
        """Return whether a simulation is running."""
        return self._simulating

    def GetProgress(self) -> float | None:
        """Return the simulation progress in percent."""
        return self._progress

    def HasResults(self) -> bool:
        """Return whether results are available."""
        return self._has_results

    def RefreshResults(self) -> None:
        """Refresh the available results."""
        if self._elapsed > 0:
            self._has_results = True

    def DeleteResults(self) -> None:
        """Delete the computed results."""
        self._elapsed = 0.0
        self._progress = 0.0
        self._has_results = False

    def ResetSimulationStatus(self) -> None:
        """Reset the simulation status."""
        self._progress = 0.0

    def GetTimeSet(self) -> MockTimeSet:
        """Return the computed time set."""
        if self._has_results or self._simulating:
            return MockTimeSet(self._computed_time_set())
        return MockTimeSet(self._planned_time_set())

    def UpdateTimeSet(self) -> None:
        """Update the time set (no-op in the mock)."""

    # ------------------------------------------------------------------
    # Physics
    # ------------------------------------------------------------------
    def _planned_time_set(self) -> list[float]:
        """Return the configured time set."""
        duration = self._solver.GetSimulationDuration()
        interval = self._solver.GetTimeInterval() or max(duration / 20.0, 1e-9)
        count = max(2, int(round(duration / interval)) + 1)
        return [duration * index / (count - 1) for index in range(count)]

    def _computed_time_set(self) -> list[float]:
        """Return the time set truncated at the current simulated time."""
        elapsed = self._elapsed
        return [time for time in self._planned_time_set() if time <= elapsed + 1e-9] or [0.0]

    def _resolve_time(self, time_step: Any) -> float:
        """Resolve a time-step reference into a simulation time in seconds."""
        times = self._computed_time_set() if self._has_results else self._planned_time_set()
        if time_step is None or time_step == "current":
            return float(times[-1])
        if isinstance(time_step, (int, float)) and not isinstance(time_step, bool):
            index = int(time_step)
            if index < 0:
                index += len(times)
            if 0 <= index < len(times):
                return float(times[index])
            return float(times[-1])
        return float(time_step)

    def _particle_groups(self) -> list[dict[str, Any]]:
        """Return the particle groups defined by the inlets of the study.

        Each inlet that feeds a particle definition forms its own group, which
        is what the Rocky ``Particle Group`` grid function reports.
        """
        groups: list[dict[str, Any]] = []
        for index, inlet in enumerate(self._inlets):
            particle = inlet.GetParticle()
            if particle is None:
                continue
            properties = inlet.GetInputPropertiesList()
            mass_flow = properties[0].GetMassFlowRate("kg/s") if properties else 0.0
            sieve = max(particle.GetMinimumSize("m"), 1e-6)
            particle_mass = PARTICLE_DENSITY * (4.0 / 3.0) * math.pi * (sieve / 2.0) ** 3
            groups.append(
                {
                    "group": index,
                    "particle": particle,
                    "mass_flow_kg_s": mass_flow,
                    "particle_mass": particle_mass,
                    "sieve": sieve,
                    "rate": mass_flow / particle_mass if particle_mass > 0 else 0.0,
                }
            )
        return groups

    def _derived(self) -> dict[str, float]:
        """Return the derived flow quantities of the study."""
        groups = self._particle_groups()
        mass_flow_kg_s = sum(group["mass_flow_kg_s"] for group in groups)
        inlet_radius = DEFAULT_INLET_RADIUS
        for inlet in self._inlets:
            surface = inlet.GetEntryPoint()
            if isinstance(surface, MockSurface):
                inlet_radius = max(surface.GetMaxRadius("m"), 1e-6)
                break

        area = math.pi * inlet_radius**2
        volumetric_flow = mass_flow_kg_s / BULK_DENSITY if mass_flow_kg_s else 0.0
        velocity = volumetric_flow / area if area > 0 else 0.0

        rate = sum(group["rate"] for group in groups)

        min_corner, max_corner = self._domain.GetCoordinateLimitsMinMax()
        domain_length = max(max_corner[0] - min_corner[0], 1e-6)
        transit = domain_length / velocity if velocity > 0 else math.inf

        return {
            "mass_flow_kg_s": mass_flow_kg_s,
            "velocity": velocity,
            "rate": rate,
            "transit": transit,
            "domain_length": domain_length,
        }

    def _particle_count(self, time: float) -> float:
        """Return the number of particles inside the domain at a given time."""
        derived = self._derived()
        transit = derived["transit"]
        held = min(time, transit) if transit != math.inf else time
        return derived["rate"] * held

    def _particle_property_array(self, name: str, time: float, count: int) -> Any:
        """Return the per-particle array of a particle property grid function."""
        import numpy as np

        rows = []
        for index in range(count):
            group = self._group_of_particle(index, count)
            if name == "Particle Group":
                rows.append([float(group.get("group", 0))])
            elif name == "Particle Mass":
                rows.append([float(group.get("particle_mass", 0.0))])
            else:  # Particle Size
                rows.append([float(group.get("sieve", DEFAULT_SIEVE_SIZE))])
        return np.array(rows, dtype=float) if rows else np.zeros((0, 1))

    def _group_of_particle(self, index: int, count: int) -> dict[str, Any]:
        """Return the group of the particle at ``index``.

        The particles are grouped in the order the groups were defined, which
        is how the mock keeps the group and mass grid functions consistent.
        """
        groups = self._particle_groups()
        if not groups:
            return {}
        per_group = [max(int(group["rate"] * 1.0), 0) for group in groups]
        if sum(per_group) == 0:
            per_group = [count // len(groups) + 1] * len(groups)
        total = sum(per_group)
        scaled = [max(int(round(per_group[i] * count / total)), 0) for i in range(len(groups))]
        scaled[-1] += count - sum(scaled)
        cursor = 0
        for position, group in enumerate(groups):
            if index < cursor + scaled[position]:
                return group
            cursor += scaled[position]
        return groups[-1]

    def _curve_data(
        self, curve_name: str
    ) -> tuple[list[float], list[float], str | None, str | None]:
        """Return ``(times, values, base_unit, default_unit)`` for a named curve.

        The values are stored in the base unit of the curve family
        (``kg/s`` for mass flow, ``m/s`` for velocities) and converted to the
        requested unit by the caller.
        """
        if not self._has_results:
            raise RuntimeError(
                "No results are available yet. Run 'rocky_run_simulation' before requesting curves."
            )
        times = self._computed_time_set()
        derived = self._derived()
        transit = derived["transit"]
        mass_flow_kg_s = derived["mass_flow_kg_s"]

        if curve_name in ("Particles Count", "Particle Count"):
            values = [self._particle_count(time) for time in times]
            base_unit = None
            default_unit = None
        elif curve_name in ("Particles Mass Flow In", "Mass Flow In"):
            values = [mass_flow_kg_s if time > 0 else 0.0 for time in times]
            base_unit = "kg/s"
            default_unit = "t/h"
        elif curve_name in ("Particles Mass Flow Out", "Mass Flow Out"):
            values = []
            for time in times:
                if transit == math.inf or time <= transit:
                    values.append(0.0)
                else:
                    ramp = min(1.0, (time - transit) / max(0.2 * transit, 1e-9))
                    values.append(mass_flow_kg_s * ramp)
            base_unit = "kg/s"
            default_unit = "t/h"
        elif curve_name == "Total Mass":
            values = [mass_flow_kg_s * min(time, transit) for time in times]
            base_unit = "kg/s"
            default_unit = "t/h"
        elif curve_name == "Kinetic Energy":
            velocity = derived["velocity"]
            values = [0.5 * mass_flow_kg_s * min(time, transit) * velocity**2 for time in times]
            base_unit = None
            default_unit = None
        else:
            available = (
                "Particles Count",
                "Particles Mass Flow In",
                "Particles Mass Flow Out",
                "Total Mass",
                "Kinetic Energy",
            )
            raise KeyError(
                f"Unknown curve {curve_name!r}. Available curves: {', '.join(available)}."
            )
        return times, values, base_unit, default_unit

    def _remove_selection(self, process: MockSelectionProcess) -> None:
        """Remove a selection process from the study."""
        if process in self._selections:
            self._selections.remove(process)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of the study."""
        derived = self._derived()
        return {
            "name": self._name,
            "particles": [
                {
                    "name": particle.GetName(),
                    "shape": particle.GetShape(),
                    "sieve_size_m": particle.GetMinimumSize("m"),
                }
                for particle in self._particles
            ],
            "surfaces": [
                {
                    "name": surface.GetName(),
                    "kind": surface.GetKind(),
                    "center_m": surface.GetCenter("m"),
                    "max_radius_m": surface.GetMaxRadius("m"),
                    "length_m": surface.GetLength("m"),
                    "width_m": surface.GetWidth("m"),
                }
                for surface in self._surfaces
            ],
            "inlets": [
                {
                    "name": inlet.GetName(),
                    "entry_point": inlet.GetEntryPoint().GetName(),
                    "mass_flow_t_h": inlet.GetInputPropertiesList()[0].GetMassFlowRate("t/h"),
                }
                for inlet in self._inlets
            ],
            "outlets": [
                {"name": outlet.GetName(), "exit_point": outlet.GetExitPoint().GetName()}
                for outlet in self._outlets
            ],
            "walls": [
                {"name": wall.GetName(), "filename": wall.GetFilename()} for wall in self._walls
            ],
            "selections": [
                {
                    "name": selection.GetName(),
                    "kind": type(selection).__name__.replace("Mock", "").replace("Process", ""),
                    "size_m": selection.GetSize("m"),
                    "center_m": selection.GetCenter("m"),
                }
                for selection in self._selections
            ],
            "domain": {
                "min_m": self._domain.GetCoordinateLimitsMinValues("m"),
                "max_m": self._domain.GetCoordinateLimitsMaxValues("m"),
                "use_boundary_limits": self._domain.GetUseBoundaryLimits(),
            },
            "solver": {
                "duration_s": self._solver.GetSimulationDuration(),
                "time_interval_s": self._solver.GetTimeInterval(),
                "processors": self._solver.GetNumberOfProcessors(),
                "execution_mode": self._solver.GetExecutionMode(),
            },
            "derived": {
                "inlet_velocity_m_s": derived["velocity"],
                "particle_rate_per_s": derived["rate"],
                "transit_time_s": (None if derived["transit"] == math.inf else derived["transit"]),
            },
            "simulation": {
                "simulating": self.IsSimulating(),
                "progress_percent": self.GetProgress(),
                "has_results": self.HasResults(),
            },
        }


class MockProject:
    """Stand-in for a Rocky project."""

    def __init__(self, filename: str | None = None) -> None:
        """Initialize the project."""
        self._filename = filename
        self._studies: dict[str, MockStudy] = {}
        self._processes: MockUserProcessCollection | None = None
        self._unsaved = False

    def GetStudy(self, study_name: str | None = None) -> MockStudy:
        """Return a study, creating the default one on first use."""
        if study_name and study_name in self._studies:
            return self._studies[study_name]
        if not self._studies:
            self._studies["Study 1"] = MockStudy("Study 1")
        return next(iter(self._studies.values()))

    def CreateStudy(self, study_name: str | None = None) -> MockStudy:
        """Create a named study."""
        name = study_name or f"Study {len(self._studies) + 1}"
        study = MockStudy(name)
        self._studies[name] = study
        return study

    def GetStudyNames(self) -> list[str]:
        """Return the study names."""
        return list(self._studies)

    def GetUserProcessCollection(self) -> MockUserProcessCollection:
        """Return the user process collection of the first study.

        In the Rocky API this accessor lives on the project, not on the
        study, so it is deliberately not exposed by ``MockStudy``.
        """
        return self.GetStudy()._processes

    def GetProjectFilename(self) -> str:
        """Return the path of the saved project file."""
        return self._filename or ""

    def HasUnsavedChanges(self) -> bool:
        """Return whether the project has unsaved changes."""
        return self._unsaved

    def SaveProject(self, filename: str | None = None) -> None:
        """Save the project to disk."""
        target = Path(filename or self._filename or "project.rocky")
        if target.parent and str(target.parent) not in ("", "."):
            target.parent.mkdir(parents=True, exist_ok=True)
        if not self._studies:
            self.GetStudy()
        payload = {
            "format": "ansys-rocky-mcp-mock",
            "version": 1,
            "project": {
                "studies": {name: study.to_dict() for name, study in self._studies.items()}
            },
        }
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self._filename = str(target)
        self._unsaved = False

    def CloseProject(self, check_save_state: bool = True) -> None:
        """Close the project."""


class MockRockyApplication:
    """Stand-in for the Rocky API application object."""

    def __init__(self, version: str = "2026R1 (mock)") -> None:
        """Initialize the application."""
        self._version = version
        self._project: MockProject | None = None

    def GetVersion(self) -> str:
        """Return the Rocky version."""
        return self._version

    def CreateProject(self) -> MockProject:
        """Create a new project."""
        self._project = MockProject()
        return self._project

    def GetProject(self) -> MockProject | None:
        """Return the current project, if any."""
        return self._project

    def OpenProject(self, filename: str) -> MockProject:
        """Open a project from disk."""
        path = Path(filename)
        if not path.exists():
            raise FileNotFoundError(f"Rocky project file not found: {filename}")
        self._project = MockProject(str(path))
        return self._project

    def SaveProject(self, filename: str | None = None) -> None:
        """Save the current project."""
        if self._project is None:
            raise RuntimeError("There is no open project to save.")
        self._project.SaveProject(filename)

    def CloseProject(self, check_save_state: bool = True) -> None:
        """Close the current project."""
        self._project = None

    def GetStudy(self, study_name: str | None = None) -> MockStudy:
        """Return a study of the current project."""
        if self._project is None:
            raise RuntimeError("There is no open project.")
        return self._project.GetStudy(study_name)

    def Exit(self) -> None:
        """Exit the application."""
        self._project = None


class MockBackend(RockyBackend):
    """Backend that serves the in-memory Rocky simulator."""

    mode = "mock"
    simulated = True

    def __init__(self, speed: float = 8.0) -> None:
        """Initialize the backend."""
        self._app = MockRockyApplication()
        self._speed = speed
        self._app.GetStudy  # noqa: B018 - keep the attribute discoverable for linters

    def probe(self) -> BackendStatus:
        """Report the mock backend status."""
        return BackendStatus(
            mode=self.mode,
            connected=True,
            simulated=True,
            rocky_available=False,
            rocky_version="2026R1 (mock)",
            installed_versions=[],
            detail=(
                "Running against the built-in Rocky simulator. Results are physically "
                "consistent but SIMULATED, not computed by Ansys Rocky."
            ),
        )

    def connect(self, mode: str = "auto") -> MockRockyApplication:
        """Return the mock application object."""
        return self._app

    def close(self) -> None:
        """Reset the mock application."""
        self._app = MockRockyApplication()
        self._app.GetStudy  # noqa: B018

    @property
    def app(self) -> MockRockyApplication:
        """Return the mock application object."""
        return self._app

    def apply_speed(self, study: MockStudy) -> None:
        """Propagate the configured mock speed to a study."""
        study.SetMockSpeed(self._speed)
