"""Mock entities for the Ansys Rocky simulator.

These classes mirror the upstream Rocky application API surface. Each one
stands in for a specific class of the real API:

===============================  =========================================
Mock class                       Upstream Rocky class
===============================  =========================================
:class:`MockParticleCollection`  ``RAParticleCollection``
:class:`MockInletsOutletsCollection` ``RAInletsOutletsCollection``
:class:`MockFluidInlet`          ``RAFluidInlet``
:class:`MockGeometryCollection`  ``RAGeometryCollection``
:class:`MockFilterProcess`       ``RAFilterProcess``
:class:`MockEulerianStatistics`  ``RAEulerianStatistics``
:class:`MockSizeDistribution`    ``RASizeDistribution``
:class:`MockConveyor`            ``RAFeedConveyor`` / ``RAReceivingConveyor``
:class:`MockTimeSet`             ``TimeSet``
===============================  =========================================

Every mock class is defined in exactly one module so that
``tests/test_api_surface.py`` validates the class the backend actually uses.
The physics, material, SPH, particle and wall mocks live in
:mod:`ansys_rocky_mcp.backends.mock_backend`.
"""

from __future__ import annotations

import math
from typing import Any

__all__ = [
    "MockConveyor",
    "MockEulerianGridFunction",
    "MockEulerianStatistics",
    "MockFilterProcess",
    "MockFluidInlet",
    "MockGeometryCollection",
    "MockGeometryGridFunction",
    "MockInletsOutletsCollection",
    "MockParticleCollection",
    "MockSizeDistribution",
    "MockTimeSet",
]


class MockParticleCollection:
    """Stand-in for the Rocky particle collection of a study."""

    def __init__(self) -> None:
        """Initialize an empty particle collection."""
        self._items: list[Any] = []

    def GetClassName(self) -> str:
        """Return the Rocky class name of the collection."""
        return "RAParticleCollection"

    def New(self) -> Any:
        """Create a new particle definition."""
        particle = MockParticleReference(self)
        self._items.append(particle)
        return particle

    def GetParticle(self, name: str) -> Any:
        """Return a particle by name."""
        for particle in self._items:
            if particle.GetName() == name:
                return particle
        raise KeyError(f"No particle named {name!r}.")

    def GetParticleNames(self) -> list[str]:
        """Return the names of the particles."""
        return [particle.GetName() for particle in self._items]

    def __len__(self) -> int:
        """Return the number of particles."""
        return len(self._items)

    def __iter__(self):
        """Iterate over the particles."""
        return iter(self._items)

    def __getitem__(self, index: int) -> Any:
        """Return a particle by index."""
        return self._items[index]


class MockParticleReference:
    """A particle created through the particle collection.

    It delegates to a real :class:`MockParticle` held by the study so the
    collection and ``study.CreateParticle()`` produce the same kind of object.
    """

    def __init__(self, collection: MockParticleCollection) -> None:
        """Initialize the reference."""
        self._collection = collection
        self._particle = _make_particle()

    def __getattr__(self, name: str) -> Any:
        """Delegate every attribute to the underlying particle."""
        return getattr(self._particle, name)

    def __setattr__(self, name: str, value: Any) -> None:
        """Delegate every attribute to the underlying particle."""
        if name in ("_collection", "_particle"):
            object.__setattr__(self, name, value)
        else:
            setattr(self._particle, name, value)


def _make_particle() -> Any:
    """Create a mock particle without importing the module that owns it."""
    from ansys_rocky_mcp.backends.mock_backend import MockParticle

    return MockParticle()


class MockParticleInletPropertiesList:
    """Stand-in for the Rocky list of particle inlet properties.

    It behaves like a list and, like the upstream ``RAList``, can create new
    entries with ``New()``.
    """

    def __init__(self) -> None:
        """Initialize an empty list."""
        self._items: list[Any] = []

    def GetClassName(self) -> str:
        """Return the Rocky class name of the list."""
        return "RAParticleInletPropertiesList"

    def New(self) -> Any:
        """Append a new property entry to the list."""
        from ansys_rocky_mcp.backends.mock_backend import MockParticleInletProperties

        entry = MockParticleInletProperties()
        self._items.append(entry)
        return entry

    def Remove(self, entry: Any) -> None:
        """Remove an entry from the list."""
        if entry in self._items:
            self._items.remove(entry)

    def Clear(self) -> None:
        """Remove every entry."""
        self._items.clear()

    def __len__(self) -> int:
        """Return the number of entries."""
        return len(self._items)

    def __iter__(self):
        """Iterate over the entries."""
        return iter(self._items)

    def __getitem__(self, index: int) -> Any:
        """Return an entry by index."""
        return self._items[index]


class MockInletsOutletsCollection:
    """Stand-in for the Rocky inlets and outlets collection of a study."""

    def __init__(self) -> None:
        """Initialize an empty collection."""
        self._inlets: list[Any] = []
        self._outlets: list[Any] = []

    def GetClassName(self) -> str:
        """Return the Rocky class name of the collection."""
        return "RAInletsOutletsCollection"

    def AddParticleInlet(self) -> Any:
        """Create a new particle inlet."""
        from ansys_rocky_mcp.backends.mock_backend import MockParticleInlet

        inlet = MockParticleInlet(None, None)
        self._inlets.append(inlet)
        return inlet

    def AddOutlet(self) -> Any:
        """Create a new outlet."""
        from ansys_rocky_mcp.backends.mock_backend import MockOutlet

        outlet = MockOutlet(None)
        self._outlets.append(outlet)
        return outlet

    def AddVolumetricInlet(self) -> Any:
        """Create a new volumetric inlet (not modelled by the mock)."""
        raise NotImplementedError("The mock backend does not model volumetric inlets.")

    def AddFluidInlet(self) -> Any:
        """Create a new fluid inlet."""
        inlet = MockFluidInlet()
        self._inlets.append(inlet)
        return inlet

    def AddCustomInput(self) -> Any:
        """Create a new custom input (not modelled by the mock)."""
        raise NotImplementedError("The mock backend does not model custom inputs.")

    def GetParticleInput(self, name: str) -> Any:
        """Return a particle inlet by name."""
        for inlet in self._inlets:
            if inlet.GetName() == name:
                return inlet
        raise KeyError(f"No particle inlet named {name!r}.")

    def GetParticleInputNames(self) -> list[str]:
        """Return the names of the particle inlets."""
        return [inlet.GetName() for inlet in self._inlets]

    def __len__(self) -> int:
        """Return the number of inlets and outlets."""
        return len(self._inlets) + len(self._outlets)

    def __iter__(self):
        """Iterate over the inlets and outlets."""
        return iter([*self._inlets, *self._outlets])


class MockFluidInlet:
    """Stand-in for a Rocky fluid inlet."""

    def __init__(self) -> None:
        """Initialize the fluid inlet."""
        self._name = "Fluid Inlet"
        self._entry_point: Any = None
        self._boundary_condition = "velocity"
        self._velocity = 0.0
        self._temperature = 20.0
        self._start_time = 0.0
        self._stop_time = 0.0
        self._injection_duration = 0.0
        self._mass_flow_kg_s = 0.0

    def GetClassName(self) -> str:
        """Return the Rocky class name of the fluid inlet."""
        return "RAFluidInlet"

    def GetName(self) -> str:
        """Return the inlet name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the inlet name."""
        self._name = value

    def GetEntryPoint(self) -> Any:
        """Return the entry point of the inlet."""
        return self._entry_point

    def SetEntryPoint(self, value: Any) -> None:
        """Set the entry point of the inlet."""
        self._entry_point = value

    def GetBoundaryCondition(self) -> str:
        """Return the boundary condition of the inlet."""
        return self._boundary_condition

    def SetBoundaryCondition(self, value: str) -> None:
        """Set the boundary condition of the inlet."""
        self._boundary_condition = value

    def GetValidBoundaryConditionValues(self) -> list[str]:
        """Return the supported boundary conditions."""
        return ["velocity", "mass_flow", "pressure"]

    def GetVelocity(self, unit: str | None = None) -> float:
        """Return the inlet velocity."""
        return self._velocity

    def SetVelocity(self, value: float, unit: str | None = None) -> None:
        """Set the inlet velocity."""
        self._velocity = float(value)

    def GetTemperature(self, unit: str | None = None) -> float:
        """Return the inlet temperature."""
        return self._temperature

    def SetTemperature(self, value: float, unit: str | None = None) -> None:
        """Set the inlet temperature."""
        self._temperature = float(value)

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

    def GetInjectionDuration(self, unit: str | None = None) -> float:
        """Return the injection duration."""
        return self._injection_duration

    def SetInjectionDuration(self, value: float, unit: str | None = None) -> None:
        """Set the injection duration."""
        self._injection_duration = float(value)

    def GetMassFlowRate(self, unit: str | None = None) -> float:
        """Return the inlet mass flow rate."""
        return self._mass_flow_kg_s

    def SetMassFlowRate(self, value: float, unit: str | None = None) -> None:
        """Set the inlet mass flow rate."""
        self._mass_flow_kg_s = float(value)


class MockGeometryCollection:
    """Stand-in for the Rocky geometry collection of a study."""

    def __init__(self, study: Any) -> None:
        """Initialize the collection bound to a study."""
        self._study = study

    def GetClassName(self) -> str:
        """Return the Rocky class name of the collection."""
        return "RAGeometryCollection"

    def GetGeometryNames(self) -> list[str]:
        """Return the names of the geometries."""
        return [wall.GetName() for wall in self._study._walls]

    def GetGeometry(self, name: str) -> Any:
        """Return a geometry by name."""
        for wall in self._study._walls:
            if wall.GetName() == name:
                return wall
        raise KeyError(f"No geometry named {name!r}.")

    def GetBoundingBox(self) -> Any:
        """Return the bounding box of the geometries as ``[min, max]``."""
        walls = list(self._study._walls)
        if not walls:
            return [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
        # The mock does not mesh the imported CAD, so every wall occupies the
        # unit cell and the box grows by one metre along X per geometry.
        return [[0.0, 0.0, 0.0], [float(len(walls)), 1.0, 1.0]]

    def RemoveGeometry(self, name: str) -> None:
        """Remove a geometry from the collection."""
        walls = self._study._walls
        for wall in list(walls):
            if wall.GetName() == name:
                walls.remove(wall)
                return
        raise KeyError(f"No geometry named {name!r}.")

    def __len__(self) -> int:
        """Return the number of geometries."""
        return len(self._study._walls)

    def __iter__(self):
        """Iterate over the geometries."""
        return iter(self._study._walls)

    def __getitem__(self, index: int) -> Any:
        """Return a geometry by index."""
        return self._study._walls[index]


class MockGeometryGridFunction:
    """Stand-in for a grid function on a Rocky geometry.

    Geometry grid functions are either *nodal* (one value per node) or
    *cell* (one value per triangle), which is what the Rocky boundary
    export script distinguishes.
    """

    def __init__(self, geometry: Any, name: str, location: str, count: int) -> None:
        """Initialize the grid function."""
        self._geometry = geometry
        self._name = name
        self._location = location
        self._count = count

    def GetName(self) -> str:
        """Return the grid function name."""
        return self._name

    def GetLocation(self) -> str:
        """Return the location of the grid function (``node`` or ``cell``)."""
        return self._location

    def GetNumberOfElements(self) -> int:
        """Return the number of nodes or cells."""
        return self._count

    def GetArray(self, time_step: Any = "current", **kwargs: Any) -> Any:
        """Return the values of the grid function."""
        import numpy as np

        values = []
        for index in range(self._count):
            if self._name.endswith(": X"):
                values.append([float(index) * 0.1])
            elif self._name.endswith(": Y"):
                values.append([float(index) * 0.05])
            elif self._name.endswith(": Z"):
                values.append([0.0])
            else:
                values.append([float(index) * 0.01])
        return np.array(values, dtype=float) if values else np.zeros((0, 1))

    def GetMax(self, unit: str | None = None, time_step: Any = "current") -> float:
        """Return the maximum value of the grid function."""
        array = self.GetArray(time_step=time_step)
        return float(array.max()) if array.size else 0.0

    def GetMin(self, unit: str | None = None, time_step: Any = "current") -> float:
        """Return the minimum value of the grid function."""
        array = self.GetArray(time_step=time_step)
        return float(array.min()) if array.size else 0.0


class MockFilterProcess:
    """Stand-in for a Rocky property (filter) process."""

    def __init__(self, parent: Any = None, name: str = "Property Process") -> None:
        """Initialize the filter process."""
        self._parent = parent
        self._name = name
        self._type = "Range"
        self._mode = "Select"
        self._min_value = 0.0
        self._max_value = 0.0
        self._cut_value = 0.0
        self._property_grid_function: Any = None

    def GetClassName(self) -> str:
        """Return the Rocky class name of the filter process."""
        return "RAFilterProcess"

    def GetName(self) -> str:
        """Return the process name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the process name."""
        self._name = value

    def GetType(self) -> str:
        """Return the filter type."""
        return self._type

    def SetType(self, value: str) -> None:
        """Set the filter type (``"Range"`` or ``"Value"``)."""
        self._type = value

    def GetMode(self) -> str:
        """Return the filter mode."""
        return self._mode

    def SetMode(self, value: str) -> None:
        """Set the filter mode (``"Cut"`` or ``"Select"``)."""
        self._mode = value

    def GetMinValue(self, unit: str | None = None) -> float:
        """Return the minimum value of the range."""
        return self._min_value

    def SetMinValue(self, value: float, unit: str | None = None) -> None:
        """Set the minimum value of the range."""
        self._min_value = float(value)

    def GetMaxValue(self, unit: str | None = None) -> float:
        """Return the maximum value of the range."""
        return self._max_value

    def SetMaxValue(self, value: float, unit: str | None = None) -> None:
        """Set the maximum value of the range."""
        self._max_value = float(value)

    def GetCutValue(self, unit: str | None = None) -> float:
        """Return the cut value."""
        return self._cut_value

    def SetCutValue(self, value: float, unit: str | None = None) -> None:
        """Set the cut value."""
        self._cut_value = float(value)

    def SetPropertyGridFunction(self, grid_function: Any) -> None:
        """Set the grid function the filter works on."""
        self._property_grid_function = grid_function

    def GetPropertyGridFunction(self) -> Any:
        """Return the grid function the filter works on."""
        return self._property_grid_function


class MockEulerianStatistics:
    """Stand-in for a Rocky Eulerian statistics process.

    Eulerian statistics bin the particles of the parent process into a
    regular grid and report the particle quantities per cell.
    """

    def __init__(self, parent: Any = None, name: str = "Eulerian Statistics") -> None:
        """Initialize the process."""
        self._parent = parent
        self._name = name
        self._divisions = (10, 10, 10)
        self._grid_functions: dict[str, MockEulerianGridFunction] = {}

    def GetClassName(self) -> str:
        """Return the Rocky class name of the process."""
        return "RAEulerianStatistics"

    def GetName(self) -> str:
        """Return the process name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the process name."""
        self._name = value

    def GetDivisions(self) -> tuple[int, int, int]:
        """Return the number of divisions along X, Y and Z."""
        return self._divisions

    def SetDivisions(self, divisions: tuple[int, int, int]) -> None:
        """Set the number of divisions along X, Y and Z."""
        self._divisions = tuple(int(value) for value in divisions)

    def GetParticleGridFunctionNames(self) -> list[str]:
        """Return the particle grid functions that can be summed."""
        return ["Particle Mass", "Particle Size", "Particle Group", "Solid Fraction"]

    def GetAvailableOperations(self) -> list[str]:
        """Return the available summation operations."""
        return ["Sum", "Average", "Minimum", "Maximum", "Standard Deviation"]

    def CreateEulerianGridFunction(self, operation: str, grid_function: str) -> Any:
        """Create a grid function that aggregates a particle grid function."""
        function = MockEulerianGridFunction(self, f"{operation} of {grid_function}")
        self._grid_functions[function.GetName()] = function
        return function

    def GetGridFunction(self, name: str) -> Any:
        """Return a grid function of the process."""
        function = self._grid_functions.get(name)
        if function is None:
            raise KeyError(
                f"No Eulerian grid function {name!r}. Available: "
                f"{', '.join(self._grid_functions) or '(none)'}."
            )
        return function

    def GetGridFunctionNames(self) -> list[str]:
        """Return the names of the Eulerian grid functions."""
        return list(self._grid_functions)


class MockEulerianGridFunction:
    """Stand-in for a grid function of an Eulerian statistics process."""

    def __init__(self, process: MockEulerianStatistics, name: str) -> None:
        """Initialize the grid function."""
        self._process = process
        self._name = name

    def GetName(self) -> str:
        """Return the grid function name."""
        return self._name

    def GetLocation(self) -> str:
        """Return the location of the grid function."""
        return "cell"

    def GetNumberOfElements(self) -> int:
        """Return the number of cells."""
        nx, ny, nz = self._process.GetDivisions()
        return nx * ny * nz

    def GetArray(self, time_step: Any = "current", **kwargs: Any) -> Any:
        """Return the per-cell values of the grid function."""
        import numpy as np

        cells = self.GetNumberOfElements()
        study = getattr(self._process, "_study", None)
        total = 0.0
        if study is not None:
            try:
                total = study._particle_count(study._resolve_time(time_step))
            except Exception:
                total = 0.0
        values = np.zeros((cells, 1), dtype=float)
        if cells:
            values[:, 0] = total / cells
        return values


class MockSizeDistribution:
    """Stand-in for one entry of a Rocky particle size distribution."""

    def __init__(self, size: float = 0.0, cumulative_percentage: float = 0.0) -> None:
        """Initialize the distribution entry."""
        self._size = size
        self._cumulative_percentage = cumulative_percentage
        self._scale_factor = 1.0

    def GetClassName(self) -> str:
        """Return the Rocky class name of the distribution entry."""
        return "RASizeDistribution"

    def GetSize(self, unit: str | None = None) -> float:
        """Return the size of the entry."""
        return self._size

    def SetSize(self, value: float, unit: str | None = None) -> None:
        """Set the size of the entry."""
        self._size = float(value)

    def GetCumulativePercentage(self) -> float:
        """Return the cumulative percentage of the entry."""
        return self._cumulative_percentage

    def SetCumulativePercentage(self, value: float) -> None:
        """Set the cumulative percentage of the entry."""
        self._cumulative_percentage = float(value)

    def GetScaleFactor(self) -> float:
        """Return the scale factor of the entry."""
        return self._scale_factor

    def SetScaleFactor(self, value: float) -> None:
        """Set the scale factor of the entry."""
        self._scale_factor = float(value)


class MockConveyor:
    """Stand-in for a Rocky feed or receiving conveyor."""

    def __init__(self, kind: str = "receiving") -> None:
        """Initialize the conveyor."""
        self._kind = kind
        self._name = f"{kind.title()} Conveyor"
        self._belt_speed = 1.0
        self._belt_width = 1.0
        self._length = 2.0
        self._temperature = 20.0
        self._thermal_boundary_condition_type = "prescribed_temperature"

    def GetClassName(self) -> str:
        """Return the Rocky class name of the conveyor."""
        return "RAFeedConveyor" if self._kind == "feed" else "RAReceivingConveyor"

    def GetName(self) -> str:
        """Return the conveyor name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the conveyor name."""
        self._name = value

    def GetBeltSpeed(self, unit: str | None = None) -> float:
        """Return the belt speed."""
        return self._belt_speed

    def SetBeltSpeed(self, value: float, unit: str | None = None) -> None:
        """Set the belt speed."""
        self._belt_speed = float(value)

    def GetBeltWidth(self, unit: str | None = None) -> float:
        """Return the belt width."""
        return self._belt_width

    def SetBeltWidth(self, value: float, unit: str | None = None) -> None:
        """Set the belt width."""
        self._belt_width = float(value)

    def GetLength(self, unit: str | None = None) -> float:
        """Return the conveyor length."""
        return self._length

    def SetLength(self, value: float, unit: str | None = None) -> None:
        """Set the conveyor length."""
        self._length = float(value)

    def GetTemperature(self, unit: str | None = None) -> float:
        """Return the conveyor temperature."""
        return self._temperature

    def SetTemperature(self, value: float, unit: str | None = None) -> None:
        """Set the conveyor temperature."""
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

    def GetBeltProfileName(self) -> str:
        """Return the belt profile name."""
        return "Default"

    def GetBeltProfile(self) -> Any:
        """Return the belt profile (not modelled by the mock)."""
        return None

    def SetBeltProfile(self, value: Any) -> None:
        """Set the belt profile (not modelled by the mock)."""

    def GetValidBeltProfileNames(self) -> list[str]:
        """Return the supported belt profile names."""
        return ["Default"]


class MockTimeSet:
    """Stand-in for the Rocky time set of a study."""

    def __init__(self, values: list[float] | None = None) -> None:
        """Initialize the time set."""
        self._values = list(values or [])

    def GetClassName(self) -> str:
        """Return the Rocky class name of the time set."""
        return "TimeSet"

    def GetValues(self) -> list[float]:
        """Return the time values in seconds."""
        return list(self._values)

    def SetValues(self, values: list[float]) -> None:
        """Set the time values in seconds."""
        self._values = list(values)

    def __len__(self) -> int:
        """Return the number of time steps."""
        return len(self._values)

    def __iter__(self):
        """Iterate over the time values."""
        return iter(self._values)

    def __getitem__(self, index: int) -> float:
        """Return a time value by index."""
        return self._values[index]

    def total_mass(self) -> float:
        """Return the total mass handled by the time set (mock helper)."""
        return sum(self._values) * 1000.0 if self._values else 0.0


def _safe_sqrt(value: float) -> float:
    """Return the square root of a non-negative value."""
    return math.sqrt(max(value, 0.0))
