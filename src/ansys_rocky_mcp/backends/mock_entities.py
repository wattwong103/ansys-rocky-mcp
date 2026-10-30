"""Mock entities for the Ansys Rocky simulator.

These classes mirror the upstream Rocky application API surface. Each one
stands in for a specific class of the real API:

===========================  =========================================
Mock class                   Upstream Rocky class
===========================  =========================================
:class:`MockPhysics`         ``RAPhysics``
:class:`MockSolidMaterial`   ``RASolidMaterial``
:class:`MockMaterialCollection` ``RAMaterialCollection``
:class:`MockMaterialsInteraction` ``RAMaterialsInteraction``
:class:`MockMaterialsInteractionCollection` ``RAMaterialsInteractionCollection``
:class:`MockParticleCollection` ``RAParticleCollection``
:class:`MockInletsOutletsCollection` ``RAInletsOutletsCollection``
:class:`MockSizeDistribution` ``RASizeDistribution``
:class:`MockSizeDistributionList` ``RASizeDistributionList``
:class:`MockConveyor`        ``RAFeedConveyor`` / ``RAReceivingConveyor``
:class:`MockTimeSet`         ``TimeSet``
===========================  =========================================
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
    "MockFluidMaterial",
    "MockGeometryCollection",
    "MockInletsOutletsCollection",
    "MockMaterialCollection",
    "MockMaterialsInteraction",
    "MockMaterialsInteractionCollection",
    "MockParticleCollection",
    "MockPhysics",
    "MockSizeDistribution",
    "MockSizeDistributionList",
    "MockSolidMaterial",
    "MockSphSettings",
    "MockTimeSet",
]


class MockPhysics:
    """Stand-in for the Rocky physics settings of a study."""

    def __init__(self) -> None:
        """Initialize the physics with the Rocky defaults."""
        self._name = "Physics"
        self._gravity_x = 0.0
        self._gravity_y = -9.81
        self._gravity_z = 0.0
        self._gravity_start_time = 0.0
        self._gravity_stop_time = 1000.0
        self._adhesion_model = "constant"
        self._normal_force_model = "linear_hysteresis"
        self._restitution_model = "constant"
        self._rolling_resistance_model = "type_3"
        self._tangential_force_model = "elastic_coulomb"
        self._impact_energy_model = "constant"
        self._enable_thermal_model = False
        self._close_packing_volume_fraction = 0.64
        self._numerical_softening_factor = 0.0
        self._search_distance_multiplier = 1.0
        self._update_distance_multiplier = 0.5
        self._exponent_limit = 1.0
        self._volume_fraction_limit = 1.0
        self._thermal_correction_model = "constant"
        self._sph_thermal_transfer_model = "constant"
        self._enable_coarse_grain_modeling = False

    # -- identity ------------------------------------------------------
    def GetName(self) -> str:
        """Return the physics name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the physics name."""
        self._name = value

    def GetClassName(self) -> str:
        """Return the Rocky class name of the physics."""
        return "RAPhysics"

    # -- gravity -------------------------------------------------------
    def GetGravityXDirection(self) -> float:
        """Return the gravity component along X."""
        return self._gravity_x

    def SetGravityXDirection(self, value: float) -> None:
        """Set the gravity component along X."""
        self._gravity_x = float(value)

    def GetGravityYDirection(self) -> float:
        """Return the gravity component along Y."""
        return self._gravity_y

    def SetGravityYDirection(self, value: float) -> None:
        """Set the gravity component along Y."""
        self._gravity_y = float(value)

    def GetGravityZDirection(self) -> float:
        """Return the gravity component along Z."""
        return self._gravity_z

    def SetGravityZDirection(self, value: float) -> None:
        """Set the gravity component along Z."""
        self._gravity_z = float(value)

    def GetGravityStartTime(self, unit: str | None = None) -> float:
        """Return the time at which gravity starts."""
        return self._gravity_start_time

    def SetGravityStartTime(self, value: float, unit: str | None = None) -> None:
        """Set the time at which gravity starts."""
        self._gravity_start_time = float(value)

    def GetGravityStopTime(self, unit: str | None = None) -> float:
        """Return the time at which gravity stops."""
        return self._gravity_stop_time

    def SetGravityStopTime(self, value: float, unit: str | None = None) -> None:
        """Set the time at which gravity stops."""
        self._gravity_stop_time = float(value)

    # -- models --------------------------------------------------------
    def GetAdhesionModel(self) -> str:
        """Return the adhesion model."""
        return self._adhesion_model

    def SetAdhesionModel(self, value: str) -> None:
        """Set the adhesion model."""
        self._adhesion_model = value

    def GetValidAdhesionModelValues(self) -> list[str]:
        """Return the supported adhesion models."""
        return ["constant", "linear", "exponential"]

    def GetNormalForceModel(self) -> str:
        """Return the normal force model."""
        return self._normal_force_model

    def SetNormalForceModel(self, value: str) -> None:
        """Set the normal force model."""
        self._normal_force_model = value

    def GetValidNormalForceModelValues(self) -> list[str]:
        """Return the supported normal force models."""
        return ["linear_hysteresis", "linear", "constant"]

    def GetRestitutionModel(self) -> str:
        """Return the restitution model."""
        return self._restitution_model

    def SetRestitutionModel(self, value: str) -> None:
        """Set the restitution model."""
        self._restitution_model = value

    def GetValidRestitutionModelValues(self) -> list[str]:
        """Return the supported restitution models."""
        return ["constant", "linear"]

    def GetRollingResistanceModel(self) -> str:
        """Return the rolling resistance model."""
        return self._rolling_resistance_model

    def SetRollingResistanceModel(self, value: str) -> None:
        """Set the rolling resistance model."""
        self._rolling_resistance_model = value

    def GetValidRollingResistanceModelValues(self) -> list[str]:
        """Return the supported rolling resistance models."""
        return ["type_1", "type_2", "type_3"]

    def GetTangentialForceModel(self) -> str:
        """Return the tangential force model."""
        return self._tangential_force_model

    def SetTangentialForceModel(self, value: str) -> None:
        """Set the tangential force model."""
        self._tangential_force_model = value

    def GetValidTangentialForceModelValues(self) -> list[str]:
        """Return the supported tangential force models."""
        return ["elastic_coulomb", "linear", "constant"]

    def GetImpactEnergyModel(self) -> str:
        """Return the impact energy model."""
        return self._impact_energy_model

    def SetImpactEnergyModel(self, value: str) -> None:
        """Set the impact energy model."""
        self._impact_energy_model = value

    def GetValidImpactEnergyModelValues(self) -> list[str]:
        """Return the supported impact energy models."""
        return ["constant", "linear"]

    # -- scalars -------------------------------------------------------
    def GetEnableThermalModel(self) -> bool:
        """Return whether the thermal model is enabled."""
        return self._enable_thermal_model

    def SetEnableThermalModel(self, value: bool) -> None:
        """Enable or disable the thermal model."""
        self._enable_thermal_model = bool(value)

    def enable_thermal_model(self, value: bool = True) -> None:
        """Enable the thermal model."""
        self._enable_thermal_model = bool(value)

    def GetClosePackingVolumeFraction(self) -> float:
        """Return the close packing volume fraction."""
        return self._close_packing_volume_fraction

    def SetClosePackingVolumeFraction(self, value: float) -> None:
        """Set the close packing volume fraction."""
        self._close_packing_volume_fraction = float(value)

    def GetNumericalSofteningFactor(self) -> float:
        """Return the numerical softening factor."""
        return self._numerical_softening_factor

    def SetNumericalSofteningFactor(self, value: float) -> None:
        """Set the numerical softening factor."""
        self._numerical_softening_factor = float(value)

    def GetSearchDistanceMultiplier(self) -> float:
        """Return the search distance multiplier."""
        return self._search_distance_multiplier

    def SetSearchDistanceMultiplier(self, value: float) -> None:
        """Set the search distance multiplier."""
        self._search_distance_multiplier = float(value)

    def GetUpdateDistanceMultiplier(self) -> float:
        """Return the update distance multiplier."""
        return self._update_distance_multiplier

    def SetUpdateDistanceMultiplier(self, value: float) -> None:
        """Set the update distance multiplier."""
        self._update_distance_multiplier = float(value)

    def GetExponentLimit(self) -> float:
        """Return the exponent limit."""
        return self._exponent_limit

    def SetExponentLimit(self, value: float) -> None:
        """Set the exponent limit."""
        self._exponent_limit = float(value)

    def GetVolumeFractionLimit(self) -> float:
        """Return the volume fraction limit."""
        return self._volume_fraction_limit

    def SetVolumeFractionLimit(self, value: float) -> None:
        """Set the volume fraction limit."""
        self._volume_fraction_limit = float(value)

    def GetThermalCorrectionModel(self) -> str:
        """Return the thermal correction model."""
        return self._thermal_correction_model

    def SetThermalCorrectionModel(self, value: str) -> None:
        """Set the thermal correction model."""
        self._thermal_correction_model = value

    def GetSphThermalTransferModel(self) -> str:
        """Return the SPH thermal transfer model."""
        return self._sph_thermal_transfer_model

    def SetSphThermalTransferModel(self, value: str) -> None:
        """Set the SPH thermal transfer model."""
        self._sph_thermal_transfer_model = value

    def GetEnableCoarseGrainModeling(self) -> bool:
        """Return whether coarse grain modeling is enabled."""
        return self._enable_coarse_grain_modeling

    def SetEnableCoarseGrainModeling(self, value: bool) -> None:
        """Enable or disable coarse grain modeling."""
        self._enable_coarse_grain_modeling = bool(value)


class MockSolidMaterial:
    """Stand-in for a Rocky solid material."""

    def __init__(self, name: str = "Material") -> None:
        """Initialize the material."""
        self._name = name
        self._density = 1000.0
        self._current_density = 1500.0
        self._youngs_modulus = 1e8
        self._poisson_ratio = 0.3
        self._specific_heat = 10.0
        self._thermal_conductivity = 100.0
        self._use_bulk_density = False
        self._bulk_density = 1600.0
        self._bulk_solid_fraction = 0.6

    def GetName(self) -> str:
        """Return the material name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the material name."""
        self._name = value

    def GetClassName(self) -> str:
        """Return the Rocky class name of the material."""
        return "RASolidMaterial"

    def GetDensity(self, unit: str | None = None) -> float:
        """Return the density."""
        return self._density

    def SetDensity(self, value: float, unit: str | None = None) -> None:
        """Set the density."""
        self._density = float(value)

    def GetCurrentDensity(self, unit: str | None = None) -> float:
        """Return the current density."""
        return self._current_density

    def SetCurrentDensity(self, value: float, unit: str | None = None) -> None:
        """Set the current density."""
        self._current_density = float(value)

    def GetYoungsModulus(self, unit: str | None = None) -> float:
        """Return Young's modulus."""
        return self._youngs_modulus

    def SetYoungsModulus(self, value: float, unit: str | None = None) -> None:
        """Set Young's modulus."""
        self._youngs_modulus = float(value)

    def GetPoissonRatio(self) -> float:
        """Return Poisson's ratio."""
        return self._poisson_ratio

    def SetPoissonRatio(self, value: float) -> None:
        """Set Poisson's ratio."""
        self._poisson_ratio = float(value)

    def GetSpecificHeat(self, unit: str | None = None) -> float:
        """Return the specific heat."""
        return self._specific_heat

    def SetSpecificHeat(self, value: float, unit: str | None = None) -> None:
        """Set the specific heat."""
        self._specific_heat = float(value)

    def GetThermalConductivity(self, unit: str | None = None) -> float:
        """Return the thermal conductivity."""
        return self._thermal_conductivity

    def SetThermalConductivity(self, value: float, unit: str | None = None) -> None:
        """Set the thermal conductivity."""
        self._thermal_conductivity = float(value)

    def GetUseBulkDensity(self) -> bool:
        """Return whether the bulk density is used."""
        return self._use_bulk_density

    def SetUseBulkDensity(self, value: bool) -> None:
        """Use the bulk density instead of the solid density."""
        self._use_bulk_density = bool(value)

    def GetBulkDensity(self, unit: str | None = None) -> float:
        """Return the bulk density."""
        return self._bulk_density

    def SetBulkDensity(self, value: float, unit: str | None = None) -> None:
        """Set the bulk density."""
        self._bulk_density = float(value)

    def GetBulkSolidFraction(self) -> float:
        """Return the bulk solid fraction."""
        return self._bulk_solid_fraction

    def SetBulkSolidFraction(self, value: float) -> None:
        """Set the bulk solid fraction."""
        self._bulk_solid_fraction = float(value)


class MockMaterialsInteraction:
    """Stand-in for the interaction between two Rocky materials."""

    def __init__(self, first: str = "", second: str = "") -> None:
        """Initialize the interaction between two materials."""
        self._first = first
        self._second = second
        self._static_friction = 0.5
        self._dynamic_friction = 0.5
        self._restitution_coefficient = 0.2
        self._tangential_stiffness_ratio = 0.25
        self._adhesive_fraction = 0.0
        self._adhesive_distance = 0.0
        self._contact_stiffness_multiplier = 1.0
        self._surface_energy = 0.0
        self._velocity_exponent = 0.5
        self._velocity_limit = 1.0

    def GetFirstMaterial(self) -> str:
        """Return the first material of the pair."""
        return self._first

    def GetSecondMaterial(self) -> str:
        """Return the second material of the pair."""
        return self._second

    def GetStaticFriction(self) -> float:
        """Return the static friction coefficient."""
        return self._static_friction

    def SetStaticFriction(self, value: float) -> None:
        """Set the static friction coefficient."""
        self._static_friction = float(value)

    def GetDynamicFriction(self) -> float:
        """Return the dynamic friction coefficient."""
        return self._dynamic_friction

    def SetDynamicFriction(self, value: float) -> None:
        """Set the dynamic friction coefficient."""
        self._dynamic_friction = float(value)

    def GetRestitutionCoefficient(self) -> float:
        """Return the restitution coefficient."""
        return self._restitution_coefficient

    def SetRestitutionCoefficient(self, value: float) -> None:
        """Set the restitution coefficient."""
        self._restitution_coefficient = float(value)

    def GetTangentialStiffnessRatio(self) -> float:
        """Return the tangential stiffness ratio."""
        return self._tangential_stiffness_ratio

    def SetTangentialStiffnessRatio(self, value: float) -> None:
        """Set the tangential stiffness ratio."""
        self._tangential_stiffness_ratio = float(value)

    def GetAdhesiveFraction(self) -> float:
        """Return the adhesive fraction."""
        return self._adhesive_fraction

    def SetAdhesiveFraction(self, value: float) -> None:
        """Set the adhesive fraction."""
        self._adhesive_fraction = float(value)

    def GetAdhesiveDistance(self, unit: str | None = None) -> float:
        """Return the adhesive distance."""
        return self._adhesive_distance

    def SetAdhesiveDistance(self, value: float, unit: str | None = None) -> None:
        """Set the adhesive distance."""
        self._adhesive_distance = float(value)

    def GetContactStiffnessMultiplier(self) -> float:
        """Return the contact stiffness multiplier."""
        return self._contact_stiffness_multiplier

    def SetContactStiffnessMultiplier(self, value: float) -> None:
        """Set the contact stiffness multiplier."""
        self._contact_stiffness_multiplier = float(value)

    def GetSurfaceEnergy(self, unit: str | None = None) -> float:
        """Return the surface energy."""
        return self._surface_energy

    def SetSurfaceEnergy(self, value: float, unit: str | None = None) -> None:
        """Set the surface energy."""
        self._surface_energy = float(value)

    def GetVelocityExponent(self) -> float:
        """Return the velocity exponent."""
        return self._velocity_exponent

    def SetVelocityExponent(self, value: float) -> None:
        """Set the velocity exponent."""
        self._velocity_exponent = float(value)

    def GetVelocityLimit(self) -> float:
        """Return the velocity limit."""
        return self._velocity_limit

    def SetVelocityLimit(self, value: float) -> None:
        """Set the velocity limit."""
        self._velocity_limit = float(value)


class MockMaterialsInteractionCollection:
    """Stand-in for the Rocky materials interaction collection."""

    def __init__(self) -> None:
        """Initialize an empty interaction collection."""
        self._items: list[MockMaterialsInteraction] = []

    def GetClassName(self) -> str:
        """Return the Rocky class name of the collection."""
        return "RAMaterialsInteractionCollection"

    def New(self) -> MockMaterialsInteraction:
        """Create a new interaction."""
        interaction = MockMaterialsInteraction()
        self._items.append(interaction)
        return interaction

    def GetMaterialsInteraction(
        self, first_material: str, second_material: str
    ) -> MockMaterialsInteraction:
        """Return the interaction between two materials, creating it when needed."""
        for interaction in self._items:
            if {interaction.GetFirstMaterial(), interaction.GetSecondMaterial()} == {
                first_material,
                second_material,
            }:
                return interaction
        interaction = MockMaterialsInteraction(first_material, second_material)
        self._items.append(interaction)
        return interaction

    def Remove(self, interaction: MockMaterialsInteraction) -> None:
        """Remove an interaction from the collection."""
        if interaction in self._items:
            self._items.remove(interaction)

    def Clear(self) -> None:
        """Remove every interaction."""
        self._items.clear()

    def __len__(self) -> int:
        """Return the number of interactions."""
        return len(self._items)

    def __iter__(self):
        """Iterate over the interactions."""
        return iter(self._items)

    def __getitem__(self, index: int) -> MockMaterialsInteraction:
        """Return an interaction by index."""
        return self._items[index]


class MockMaterialCollection:
    """Stand-in for the Rocky material collection of a study."""

    def __init__(self) -> None:
        """Initialize the collection with the Rocky default materials."""
        self._items: list[MockSolidMaterial] = []
        self._interactions = MockMaterialsInteractionCollection()
        self._bulk_solid_fraction = 0.6
        self._defaults = {
            "Default Particles": MockSolidMaterial("Default Particles"),
            "Default Boundary": MockSolidMaterial("Default Boundary"),
            "Default Belt": MockSolidMaterial("Default Belt"),
        }
        for material in self._defaults.values():
            material.SetDensity(2500.0)
            material.SetCurrentDensity(2500.0)

    def GetClassName(self) -> str:
        """Return the Rocky class name of the collection."""
        return "RAMaterialCollection"

    def AddSolidMaterial(self) -> MockSolidMaterial:
        """Create a new solid material."""
        material = MockSolidMaterial(f"Material {len(self._items) + 1}")
        self._items.append(material)
        return material

    def AddFluidMaterial(self) -> MockFluidMaterial:
        """Create a new fluid material."""
        material = MockFluidMaterial(f"Fluid {len(self._items) + 1}")
        self._items.append(material)
        return material

    def GetFluidMaterial(self, name: str) -> MockFluidMaterial | None:
        """Return a fluid material by name."""
        for material in self._items:
            if isinstance(material, MockFluidMaterial) and material.GetName() == name:
                return material
        return None

    def GetSolidMaterial(self, name: str) -> MockSolidMaterial | None:
        """Return a solid material by name."""
        for material in self._defaults.values():
            if material.GetName() == name:
                return material
        for material in self._items:
            if material.GetName() == name:
                return material
        return None

    def GetDefaultParticleMaterial(self) -> MockSolidMaterial:
        """Return the default particle material."""
        return self._defaults["Default Particles"]

    def GetDefaultBoundaryMaterial(self) -> MockSolidMaterial:
        """Return the default boundary material."""
        return self._defaults["Default Boundary"]

    def GetDefaultBeltMaterial(self) -> MockSolidMaterial:
        """Return the default belt material."""
        return self._defaults["Default Belt"]

    def GetDefaultSolidMaterials(self) -> list[MockSolidMaterial]:
        """Return the default solid materials."""
        return list(self._defaults.values())

    def GetMaterialsInteractionCollection(self) -> MockMaterialsInteractionCollection:
        """Return the materials interaction collection."""
        return self._interactions

    def GetBulkSolidFraction(self) -> float:
        """Return the bulk solid fraction."""
        return self._bulk_solid_fraction

    def SetBulkSolidFraction(self, value: float) -> None:
        """Set the bulk solid fraction."""
        self._bulk_solid_fraction = float(value)

    def New(self) -> MockSolidMaterial:
        """Create a new solid material."""
        return self.AddSolidMaterial()

    def Remove(self, material: MockSolidMaterial) -> None:
        """Remove a material from the collection."""
        if material in self._items:
            self._items.remove(material)

    def Clear(self) -> None:
        """Remove every user material."""
        self._items.clear()

    def __len__(self) -> int:
        """Return the number of user materials."""
        return len(self._items)

    def __iter__(self):
        """Iterate over the user materials."""
        return iter(self._items)

    def __getitem__(self, index: int) -> MockSolidMaterial:
        """Return a user material by index."""
        return self._items[index]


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


class MockFluidMaterial:
    """Stand-in for a Rocky fluid material."""

    def __init__(self, name: str = "Fluid") -> None:
        """Initialize the fluid material."""
        self._name = name
        self._density = 1000.0
        self._viscosity = 0.001
        self._specific_heat = 10.0
        self._thermal_conductivity = 100.0
        self._rheological_model_type = "newtonian"

    def GetName(self) -> str:
        """Return the material name."""
        return self._name

    def SetName(self, value: str) -> None:
        """Set the material name."""
        self._name = value

    def GetClassName(self) -> str:
        """Return the Rocky class name of the material."""
        return "RAFluidMaterial"

    def GetDensity(self, unit: str | None = None) -> float:
        """Return the density."""
        return self._density

    def SetDensity(self, value: float, unit: str | None = None) -> None:
        """Set the density."""
        self._density = float(value)

    def GetViscosity(self, unit: str | None = None) -> float:
        """Return the viscosity."""
        return self._viscosity

    def SetViscosity(self, value: float, unit: str | None = None) -> None:
        """Set the viscosity."""
        self._viscosity = float(value)

    def GetSpecificHeat(self, unit: str | None = None) -> float:
        """Return the specific heat."""
        return self._specific_heat

    def SetSpecificHeat(self, value: float, unit: str | None = None) -> None:
        """Set the specific heat."""
        self._specific_heat = float(value)

    def GetThermalConductivity(self, unit: str | None = None) -> float:
        """Return the thermal conductivity."""
        return self._thermal_conductivity

    def SetThermalConductivity(self, value: float, unit: str | None = None) -> None:
        """Set the thermal conductivity."""
        self._thermal_conductivity = float(value)

    def GetRheologicalModelType(self) -> str:
        """Return the rheological model type."""
        return self._rheological_model_type

    def SetRheologicalModelType(self, value: str) -> None:
        """Set the rheological model type."""
        self._rheological_model_type = value

    def GetValidRheologicalModelTypeValues(self) -> list[str]:
        """Return the supported rheological model types."""
        return ["newtonian", "herschel_bulkley"]


class MockSphSettings:
    """Stand-in for the Rocky SPH settings of a study."""

    def __init__(self) -> None:
        """Initialize the SPH settings."""
        self._enabled = False
        self._fluid_material: Any = None
        self._eulerian_solution_enabled = False
        self._atmosphere_pressure = 101325.0
        self._kernel_type = "cubic"
        self._solver = "default"

    def GetClassName(self) -> str:
        """Return the Rocky class name of the SPH settings."""
        return "RASPHSettings"

    def GetEnabled(self) -> bool:
        """Return whether SPH is enabled."""
        return self._enabled

    def SetEnabled(self, value: bool) -> None:
        """Enable or disable SPH."""
        self._enabled = bool(value)

    def GetFluidMaterial(self) -> Any:
        """Return the fluid material used by SPH."""
        return self._fluid_material

    def SetFluidMaterial(self, value: Any) -> None:
        """Set the fluid material used by SPH."""
        self._fluid_material = value

    def GetEulerianSolutionEnabled(self) -> bool:
        """Return whether the Eulerian solution is enabled."""
        return self._eulerian_solution_enabled

    def SetEulerianSolutionEnabled(self, value: bool) -> None:
        """Enable or disable the Eulerian solution."""
        self._eulerian_solution_enabled = bool(value)

    def EnableEulerianSolution(self) -> None:
        """Enable the Eulerian solution."""
        self._eulerian_solution_enabled = True

    def DisableEulerianSolution(self) -> None:
        """Disable the Eulerian solution."""
        self._eulerian_solution_enabled = False

    def GetAtmosphericPressure(self, unit: str | None = None) -> float:
        """Return the atmospheric pressure."""
        return self._atmosphere_pressure

    def SetAtmosphericPressure(self, value: float, unit: str | None = None) -> None:
        """Set the atmospheric pressure."""
        self._atmosphere_pressure = float(value)

    def GetKernelType(self) -> str:
        """Return the SPH kernel type."""
        return self._kernel_type

    def SetKernelType(self, value: str) -> None:
        """Set the SPH kernel type."""
        self._kernel_type = value

    def GetSolver(self) -> str:
        """Return the SPH solver."""
        return self._solver

    def SetSolver(self, value: str) -> None:
        """Set the SPH solver."""
        self._solver = value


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
        """Return the bounding box of the geometries."""
        return self._study._geometry_bounding_box()

    def RemoveGeometry(self, name: str) -> None:
        """Remove a geometry from the collection."""
        self._study._remove_wall(name)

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

    def __init__(self, parent: Any = None) -> None:
        """Initialize the filter process."""
        self._parent = parent
        self._name = "Property Process"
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


class MockSizeDistributionList:
    """Stand-in for a Rocky particle size distribution list."""

    def __init__(self) -> None:
        """Initialize an empty distribution list."""
        self._items: list[MockSizeDistribution] = []
        self._size_type = "sieve"
        self._cgm_scale_factor = 1.0

    def GetClassName(self) -> str:
        """Return the Rocky class name of the distribution list."""
        return "RASizeDistributionList"

    def New(self) -> MockSizeDistribution:
        """Append a new entry to the distribution."""
        entry = MockSizeDistribution()
        self._items.append(entry)
        return entry

    def GetSizeType(self) -> str:
        """Return the size type of the distribution."""
        return self._size_type

    def SetSizeType(self, value: str) -> None:
        """Set the size type of the distribution."""
        self._size_type = value

    def GetValidSizeTypeValues(self) -> list[str]:
        """Return the supported size types."""
        return ["sieve", "equivalent_diameter", "custom"]

    def GetCgmScaleFactor(self) -> float:
        """Return the coarse grain modeling scale factor."""
        return self._cgm_scale_factor

    def SetCgmScaleFactor(self, value: float) -> None:
        """Set the coarse grain modeling scale factor."""
        self._cgm_scale_factor = float(value)

    def __len__(self) -> int:
        """Return the number of entries."""
        return len(self._items)

    def __iter__(self):
        """Iterate over the entries."""
        return iter(self._items)

    def __getitem__(self, index: int) -> MockSizeDistribution:
        """Return an entry by index."""
        return self._items[index]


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
