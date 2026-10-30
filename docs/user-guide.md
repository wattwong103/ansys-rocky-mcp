# User guide

How to drive Ansys Rocky from an AI assistant. The tools are stateful, so a
session builds one study at a time.

---

## The mental model

A Rocky study is built in this order:

```
project  →  study  →  elements  →  settings  →  run  →  results
```

- A **project** holds one or more studies and is saved as a `.rocky` file.
- A **study** holds the geometry, the particles, the inlets and outlets, the
  physics and the solver settings.
- The **elements** are the things you create: surfaces, particles, inlets,
  walls, conveyors, selections.

Always confirm the setup before running:

```
rocky_describe_study
```

It returns every element with its class and key parameters, the domain, the
solver settings and the simulation state.

---

## Object identifiers

Rocky hands back opaque API objects that cannot be referenced later, so the
server assigns each one a short, stable identifier:

| Category | Example | Created by |
|---|---|---|
| Surface | `surface_1` | `rocky_create_surface` |
| Particle | `particle_1` | `rocky_create_particle` |
| Inlet | `inlet_1` | `rocky_create_inlet`, `rocky_create_fluid_inlet` |
| Outlet | `outlet_1` | `rocky_create_outlet` |
| Wall | `wall_1` | `rocky_import_wall` |
| Material | `material_1` | `rocky_create_material` |
| Conveyor | `conveyor_1` | `rocky_create_conveyor` |
| Selection | `selection_1` | `rocky_create_selection`, `rocky_create_cube_process`, `rocky_create_property_process`, `rocky_create_eulerian_statistics` |
| Motion | `motion_1` | `rocky_set_motion` |

Pass the identifier to the next tool. `rocky_list_processes` lists everything
that has been created so far.

---

## Building a DEM study

### 1. Geometry and boundaries

```
rocky_import_wall      {path: "tray.stl"}
rocky_set_wall_properties {wall_id: "wall_1", boundary_mass: 100, material: "Steel"}
```

A wall is imported geometry. Give it a mass and a material when the forces
on it matter.

### 2. Surfaces

Surfaces are the injection and extraction points.

```
rocky_create_surface   {kind: "circular", radius: 0.3, center: [0, 0, 0]}
rocky_create_surface   {kind: "rectangular", length: 3, width: 3, center: [5, 0, 0]}
```

Orientation matters when a surface must face a particular way:

```
rocky_set_surface_properties {surface_id: "surface_2", orientation_angles: [0, 0, 90]}
```

### 3. Particles

```
rocky_create_particle  {shape: "sphere", sieve_size: 0.05}
```

A single sieve size is a simplification. A real granular material has a
distribution:

```
rocky_set_size_distribution {
  particle_id: "particle_1",
  sizes: [0.1, 0.05, 0.025],
  cumulative_percentages: [100, 75, 20]
}
```

The percentages are cumulative: 100 % of the material is finer than 0.1 m,
75 % finer than 0.05 m, and so on.

Other particle properties:

```
rocky_set_particle_properties {
  particle_id: "particle_1",
  shape: "polyhedron",
  number_of_corners: 14,
  rolling_resistance: 0.1,
  material: "Granite"
}
```

### 4. Inlets and outlets

```
rocky_create_inlet {
  surface_id: "surface_1",
  particle_id: "particle_1",
  mass_flow_rate: 1000,
  unit: "t/h"
}
rocky_create_outlet {surface_id: "surface_2"}
```

The mass flow rate can be refined afterwards:

```
rocky_set_inlet_properties {
  inlet_id: "inlet_1",
  target_normal_velocity: 1.0,
  use_target_normal_velocity: true,
  stop_time: 10.0
}
```

### 5. Domain

```
rocky_set_domain {
  min_values: [-5, -1.5, -1.5],
  max_values: [5, 1.5, 1.5],
  cartesian_periodic_directions: "none"
}
```

The domain must be large enough that particles do not leave it before the
run ends.

### 6. Physics

This is what makes a DEM study meaningful.

```
rocky_set_physics {
  gravity_y: -9.81,
  normal_force_model: "linear_hysteresis",
  restitution_model: "constant",
  rolling_resistance_model: "type_3",
  tangential_force_model: "elastic_coulomb"
}
```

`rocky_set_physics` reports the valid values for every model it knows, so
the assistant does not have to guess them.

### 7. Materials and interactions

```
rocky_create_material {
  name: "Granite", density: 2700, youngs_modulus: 5e10, poisson_ratio: 0.25
}
rocky_set_material_interaction {
  first_material: "Default Particles",
  second_material: "Granite",
  static_friction: 0.6,
  dynamic_friction: 0.45,
  restitution_coefficient: 0.15
}
```

The interaction is what governs whether particles slide or bounce.

### 8. Motion

```
rocky_set_motion {
  kind: "rotation",
  targets: ["surface_2"],
  angular_velocity: [0, 0.5, 0],
  unit: "rad/s"
}
```

### 9. Solver

```
rocky_set_simulation_settings {
  duration: 2.0,
  time_interval: 0.1,
  processors: 4,
  execution_mode: "parallel"
}
```

---

## Running and monitoring

```
rocky_run_simulation   {non_blocking: true}
rocky_simulation_status
rocky_wait_for_completion {timeout: 600}
```

`non_blocking: true` returns immediately and lets the assistant poll. Use it
for anything longer than a few seconds; a blocking call ties up the
conversation.

---

## Reading the results

Discover what is available rather than guessing names:

```
rocky_list_output_properties     # the curves
rocky_list_grid_functions       # the field data
```

Then read them:

```
rocky_get_curve {name: "Particles Count"}
rocky_get_curve {name: "Particles Mass Flow In", unit: "t/h"}
rocky_get_grid_function_stats {name: "Velocity : Translational : Absolute"}
rocky_get_time_set
```

To look at a region:

```
rocky_create_selection {kind: "cylinder", size: [1, 1, 1], center: [0, 0, 0]}
rocky_get_curve {name: "Particles Count", selection_id: "selection_1"}
```

---

## Cell-wise analysis

Rocky bins particles into cells with an Eulerian statistics process, and
filters them with a property process. Together they are the building blocks
of the official Ansys cell-wise scripts:

```
rocky_create_property_process {
  grid_function: "Particle Group",
  filter_type: "Value",
  cut_value: 1.0
}
rocky_create_eulerian_statistics {divisions: [10, 10, 10]}
```

A cube selection restricts the analysis to a region:

```
rocky_create_cube_process {size: [1, 2, 3], center: [0, 0, 0]}
```

---

## Exporting

```
rocky_export_results {
  kind: "particles_stl",
  path: "particle.stl",
  entities: ["particle_1"]
}
rocky_export_particle_data  {path: "particles.csv"}
rocky_export_geometry_data  {geometry: "tray", path: "boundary.csv"}
```

The export kinds are `particles_stl`, `geometry_stl`, `geometry_loads` and
`fem_forces`.

---

## SPH (the fluid mode)

```
rocky_create_material  {name: "Water", kind: "fluid", density: 1000, viscosity: 0.001}
rocky_set_sph_settings {enabled: true, fluid_material: "Water"}
rocky_create_fluid_inlet {
  surface_id: "surface_1",
  boundary_condition: "velocity",
  velocity: 1.0,
  temperature: 150.0
}
```

---

## The escape hatch

When a tool does not cover what you need, run Python directly against the
same Rocky session:

```
rocky_run_python {code: "print(len(study.GetParticles().GetGridFunctionNames()))"}
```

The session keeps state between calls, so variables survive.

For plots:

```
rocky_custom_plot {plot_code: "..."}
```

`matplotlib.pyplot` and `save_matplotlib_plot()` are already available in that
session.

---

## Session history

```
rocky_get_command_history {format: "numbered"}
```

Every mutating tool records what it did, which is useful when a study is not
behaving as expected.
