# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.0] - 2026-10-30

Standalone: the server installs and runs on its own.

### Added

**No other Ansys distribution is required.** The Common MCP foundation the
server builds on (`context`, `helpers`, `logging_config`, `server` and
`tools`) is vendored into `ansys_rocky_mcp._foundation`, with the upstream
Apache-2.0 license and a `NOTICE` that records where the code came from.
`pip install ansys-rocky-mcp` now pulls in no Ansys package at all.

**One-command setup.** The client registration moved out of `scripts/` and
into the package as `ansys_rocky_mcp.clients`, so it ships with the
install:

```
ansys-rocky-mcp setup     # register with every detected MCP client
ansys-rocky-mcp setup --remove  # take it back out again
ansys-rocky-mcp doctor    # report the environment before the first session
```

The setup command detects Claude Code, Claude Desktop, MiniMax Code, Cursor
and Codex, is idempotent, backs up every file it touches, and refuses to
rewrite a configuration it cannot parse instead of destroying it.

### Documentation

A complete guide set for people installing and using the server:

| Guide | What it covers |
|---|---|
| `docs/getting-started.md` | Install, register, first session, which backend you are on |
| `docs/user-guide.md` | Building a study, running it, reading the results |
| `docs/tool-reference.md` | All 49 tools with their parameters |
| `docs/prompts.md` | A prompt library for common tasks |
| `docs/cli.md` | Every flag and environment variable |
| `docs/troubleshooting.md` | What to do when something does not work |
| `docs/mcp-clients.md` | Manual configuration for each client |
| `docs/README.md` | The documentation index |
| `AGENTS.md` | How to work on the repository |

The [tool reference](docs/tool-reference.md) is **generated** from the
registered tools by `scripts/generate_tool_reference.py`, so it cannot drift
from the code. The CI workflow checks that the committed reference is
current, exactly as it does for the Rocky API index, and a test asserts that
every documentation link resolves.

### Changed

- `ansys-rocky-core` is now an optional extra (`pip install
  ansys-rocky-mcp[rocky]`). It is only needed to drive a real Ansys Rocky
  application; the simulator backend works without it.
- `matplotlib` is now an optional extra (`pip install
  ansys-rocky-mcp[plot]`), needed only by `rocky_custom_plot`.
- The core dependencies are `fastmcp`, `numpy` and `pydantic-settings`.
- When an optional package is missing, the tool reports the exact install
  command instead of a traceback.
- `scripts/register_clients.py` is now a thin wrapper over the packaged
  command and keeps working as before.

### Fixed

- Importing the package no longer pulls in any `ansys.*` module. A test
  asserts this in a clean subprocess, so the standalone property cannot
  regress.

## [0.3.0] - 2026-10-30

SPH, geometry analysis and the Rocky analysis processes.

### Added

**SPH (the fluid mode of Rocky)**

- `rocky_create_material` now takes `kind`, so a fluid material can be created
  with its viscosity, and `rocky_set_sph_settings` configures the SPH solver
  (enabled, fluid material, Eulerian solution, atmospheric pressure, kernel).
- `rocky_create_fluid_inlet` creates a fluid inlet with its boundary
  condition, velocity, temperature and injection window.

**Geometry analysis**

- `rocky_list_geometries` lists the imported walls and the bounding box that
  contains them, which is what the official Rocky mixing script uses to size
  its analysis region.
- `rocky_get_geometry_grid_functions` lists the grid functions of a geometry
  with their location (nodal or cell).
- `rocky_export_geometry_data` writes the per-node and per-cell values of a
  geometry to CSV, the data of the official Rocky boundary export script.

**Analysis processes**

- `rocky_create_cube_process`, `rocky_create_property_process` and
  `rocky_create_eulerian_statistics` create the processes that the official
  Rocky scripts build their cell-wise analyses on: a property filter on a grid
  function, and the Eulerian statistics that bin the particles into cells.

### Changed

- The mock backend gained the fluid material, SPH settings, fluid inlet,
  geometry collection, property filter, cube and Eulerian statistics classes,
  each mirroring its upstream counterpart exactly.
- The guard in `tests/test_api_surface.py` checks every mock class, so the
  mock cannot hide a call that does not exist in the real Rocky.
- The mock particles are now grouped by the inlet that feeds them, so the
  `Particle Group`, `Particle Mass` and `Particle Size` grid functions report
  consistent per-particle values.

### Infrastructure

- A GitHub Actions workflow runs the tests on Python 3.12 and 3.13, lints,
  checks the formatting, audits the Rocky API calls against the upstream
  stubs, verifies that the committed API index is current, and builds and
  checks the distributions.
- The package ships a `py.typed` marker.

## [0.2.0] - 2026-10-30

Study fidelity and Common MCP conformance.

### Added

**Common MCP conformance**

- Tool sets published through the `toolsets://definition` resource, which several Ansys
  products use to discover and display the available capabilities. Every tool carries a
  tag and the tool list of each set is derived from those tags, so a set can never drift
  away from the tools it claims to contain. The sets are `session`, `project`, `setup`,
  `simulation`, `post_processing` and `scripting`.
- Official logging through `ansys.common.mcp.logging_config`, replacing the direct
  writes to stderr.
- Session metadata (`session_id`, `start_time`, statistics) and a command history that
  records what the agent did, exposed through `rocky_get_command_history`.
- `rocky_custom_plot`, rendering a Matplotlib figure from Python code.

**Study fidelity** — the tool surface now covers the capabilities the official Ansys
Rocky scripts use, which were missing:

- `rocky_set_physics` for gravity and the contact models (adhesion, normal force,
  restitution, rolling resistance, tangential force, impact energy, thermal model).
- `rocky_create_material` and `rocky_set_material_interaction` for materials and how
  they interact (friction, restitution, adhesion, stiffness).
- `rocky_set_particle_properties` and `rocky_set_size_distribution` for particle shape,
  material, rolling resistance and a real sieve distribution.
- `rocky_set_wall_properties` for the boundary mass, translation, material and
  temperature of an imported wall.
- `rocky_set_surface_properties` for the size, center and orientation of a surface.
- `rocky_set_inlet_properties` for the mass flow, target normal velocity and injection
  window of an inlet.
- `rocky_create_conveyor` for feed and receiving conveyors.
- `rocky_set_study_info` for the name, description and customer of the study.
- `rocky_get_time_set` and `rocky_export_particle_data`, the per-particle CSV export
  of the official Rocky export script.
- `rocky_set_domain` gained the periodic directions and the domain type.
- `rocky_set_simulation_settings` gained the simulation target and compressed files.

### Fixed

- `study.GetTimeSet()` returns a `TimeSet` object upstream, not a list. The tools now
  read the values through `GetValues()` with a fallback for older builds.
- `rocky_create_inlet` now creates the inlet property entry the way the official Rocky
  scripts do when the API hands back an inlet without one.

### Changed

- The mock backend grew the physics, material, collection, conveyor and size
  distribution classes, each mirroring its upstream counterpart exactly.
- `tests/test_api_surface.py` now checks every mock class against the upstream API, so
  the mock can no longer hide a call that does not exist in the real Rocky.

## [0.1.0] - 2026-10-30

First release.

- 25 tools across session, project, setup, run control and results.
- Two backends: `pyrocky` for a real Ansys Rocky and a built-in in-memory simulator.
- Object identifiers such as `surface_1` so that created objects can be referenced
  later.
- Result export through the Rocky export toolkit and output property discovery.
- `scripts/audit_api_calls.py` cross-checks the Rocky API calls against the upstream
  `ansys/pyrocky` type stubs.
- `scripts/register_clients.py` registers the server with Claude Code, Claude Desktop,
  Cursor and Codex.
