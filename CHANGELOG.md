# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
