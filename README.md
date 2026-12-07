# ansys-rocky-mcp

**Model Context Protocol (MCP) server for Ansys Rocky** — the discrete element method (DEM)
solver. Drive Rocky studies, run simulations and post-process results from Claude, MiniMax
Code, Codex, Cursor, Kimi or any other MCP client.

Built on the official [`ansys-common-mcp`](https://common-mcp.docs.pyansys.com/) foundation,
so it follows the same extension pattern as the other PyAnsys MCP servers
(`pymapdl-mcp`, `pyfluent-mcp`, `pymechanical-mcp`, …).

---

## Why this exists

Ansys ships first-party MCP servers for Fluent, Mechanical, MAPDL, AEDT, CFX and Lumerical.
**There is no MCP server for Rocky.** The only Rocky automation that exists today is the
Python client library [`ansys-rocky-core`](https://pypi.org/project/ansys-rocky-core/),
which is an API, not an MCP server — so an AI assistant cannot call it without the user
writing the PyRocky boilerplate by hand every time.

This project closes that gap: a stateful, tool-based MCP server that lets an AI build a
Rocky study, run it, and read the results.

---

## Status

| | |
|---|---|
| **Version** | 0.4.0 |
| **Tools** | 69 in 6 tool sets (session, project, setup, simulation, post-processing, scripting) |
| **Transport** | `stdio` (default) and `http` |
| **Dependencies** | Python ≥ 3.12, `fastmcp`, `numpy`, `pydantic-settings` — no other Ansys package |
| **Verified** | Full workflow end-to-end over a real MCP stdio handshake, plus the full `python -m pytest tests/` suite |
| **Real solver** | Needs a locally installed + licensed **Ansys Rocky 2024 R2 or newer** |

### Documentation

| Guide | What it covers |
|---|---|
| [Documentation index](docs/README.md) | Every guide, and which one you need |
| [Getting started](docs/getting-started.md) | Install, register with your client, first session |
| [User guide](docs/user-guide.md) | Building a study, running it, reading the results |
| [Tool reference](docs/tool-reference.md) | All 49 tools with their parameters (generated from the code) |
| [Prompt library](docs/prompts.md) | Ready-made prompts for common tasks |
| [Command line](docs/cli.md) | Every flag, and the environment variables |
| [Troubleshooting](docs/troubleshooting.md) | What to do when something does not work |
| [Client setup](docs/mcp-clients.md) | Manual configuration for each MCP client |

### ⚠️ Read this before trusting numbers

The server has two backends:

- **`pyrocky`** — drives a real Ansys Rocky application through PyRocky.
- **`mock`** — a built-in in-memory Rocky simulator. It models the study bookkeeping
  (project, particles, surfaces, inlets, outlets, selections, domain and solver settings)
  and produces **physically consistent but simulated** time series.

**Every response carries `backend` and `simulated` fields.** When `simulated` is `true`,
the numbers did **not** come from Ansys Rocky. The server instructions tell the AI to say
so explicitly.

The default backend is `auto`, which uses the real Rocky when it is installed and
**fails with an actionable error when it is not**. It never silently substitutes simulated
numbers for solver output.

---

## Install

The server is **standalone**: it needs Python ≥ 3.12 and nothing else. No
other Ansys distribution, no virtualenv gymnastics, no hand-edited JSON.

```bash
pip install ansys-rocky-mcp
```

Then register it with every MCP client on your machine:

```bash
ansys-rocky-mcp setup
```

That detects Claude Code, Claude Desktop, MiniMax Code, Cursor and Codex,
adds the server to each one, and prints what it changed. It is idempotent and
backs up every file it touches.

Check your environment at any time:

```bash
ansys-rocky-mcp doctor
```

```
Ansys Rocky MCP - environment

  python            3.13.7 (/usr/bin/python3)

  optional dependencies
    ansys-rocky-core     missing    (drive a real Ansys Rocky application)
      pip install ansys-rocky-mcp[rocky]
    matplotlib           missing    (the rocky_custom_plot tool)
      pip install ansys-rocky-mcp[plot]

  Ansys Rocky
    no Ansys installation found
      the simulator backend works without Ansys; use --backend auto for the real solver

  MCP clients
    Claude Code      registered
    Claude Desktop   registered
    MiniMax Code     registered
    Cursor           registered
    Codex            registered
```

The simulator backend works out of the box. To drive a **real** Ansys Rocky
application, install the extra and switch the backend:

```bash
pip install ansys-rocky-mcp[rocky]
ansys-rocky-mcp setup --backend auto
```

That needs Ansys Rocky 2024 R2 or newer with `AWP_ROOT242` (or newer) set.

<details>
<summary>Installing from source</summary>

```bash
git clone https://github.com/ansys/ansys-rocky-mcp.git
cd ansys-rocky-mcp

python -m venv .venv
.venv/Scripts/pip install -e .          # Windows
# .venv/bin/pip install -e .           # Linux / macOS
```

Use `pip install -e ".[dev]"` for the test and lint tools, or `".[all]"` for
the optional Rocky and plotting extras.

</details>

---

## Quick start

### Run it

```bash
ansys-rocky-mcp                      # the MCP server, over stdio
ansys-rocky-mcp --backend mock       # with the built-in simulator
ansys-rocky-mcp --backend auto       # with a real Ansys Rocky application
```

### As an MCP server over HTTP

```bash
ansys-rocky-mcp --backend mock --transport http --http-port 8080
```

---

## Client setup

The server speaks standard MCP over `stdio`, so it works with any MCP client. Full
per-client instructions are in [`docs/mcp-clients.md`](docs/mcp-clients.md).

### Claude Desktop

`%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ansys-rocky": {
      "command": "N:\\ansys-rocky-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "ansys_rocky_mcp", "--backend", "mock"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add --scope user ansys-rocky "N:\ansys-rocky-mcp\.venv\Scripts\python.exe" -m ansys_rocky_mcp --backend mock
```

### MiniMax Code

```json
{
  "mcpServers": {
    "ansys-rocky": {
      "type": "stdio",
      "command": "N:\\ansys-rocky-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "ansys_rocky_mcp", "--backend", "mock"]
    }
  }
}
```

### Codex CLI

`~/.codex/config.toml`:

```toml
[mcp_servers.ansys-rocky]
command = "N:\\ansys-rocky-mcp\\.venv\\Scripts\\python.exe"
args = ["-m", "ansys_rocky_mcp", "--backend", "mock"]
startup_timeout_sec = 90
```

### Registering in one command

`scripts/register_clients.py` applies the Claude Code, Claude Desktop, Cursor and Codex
configuration for you — idempotently, with a backup of each file:

```bash
.venv/Scripts/python.exe scripts/register_clients.py --backend mock
.venv/Scripts/python.exe scripts/register_clients.py --verify
```

`--verify` prints the registration state of every client, so the claim is checkable
rather than asserted. MiniMax Code is managed by its own runtime; ask the assistant to
register the server, or edit `~/.minimax/mcp.json`.

> **Claude Desktop:** the running application rewrites its configuration file when it
> exits, which drops any entry added while it is open. Close Claude Desktop before
> running the script, then start it again. The script warns when it detects this.

---

## Tool surface

### Session

| Tool | Purpose |
|---|---|
| `rocky_status` | Backend, Rocky availability, detected versions, project and simulation state. Never launches Rocky. |
| `rocky_connect` | Launch or attach to Rocky (`auto` / `launch` / `attach`). |
| `rocky_disconnect` | Close the session. |

### Project

| Tool | Purpose |
|---|---|
| `rocky_create_project` | Create an empty project. |
| `rocky_open_project` | Open a `.rocky` project file. |
| `rocky_save_project` | Save the project. |
| `rocky_close_project` | Close the project. |
| `rocky_describe_study` | Full snapshot: elements, domain, solver, processes, simulation state. |
| `rocky_set_study_info` | Record the study name, description and customer. |

### Study setup

| Tool | Purpose |
|---|---|
| `rocky_import_wall` | Import geometry, with Y/Z swap, CAD split, and mesh size. |
| `rocky_create_surface` | Create a circular or rectangular surface. |
| `rocky_create_feed_conveyor` | Create a feed conveyor, including return-belt angle and out-of-plane offset. |
| `rocky_create_receiving_conveyor` | Create a receiving conveyor with belt motion, profile, and alignment. |
| `rocky_create_particle` | Create a particle, including size type, rolling resistance, and breakage. |
| `rocky_set_size_distribution` | Set a particle's size distribution, minimum size, and surface energy. |
| `rocky_create_material` | Create a solid material, including thermal properties, and assign it. |
| `rocky_set_material_interaction` | Set friction, restitution, adhesion distance, and stiffness between two materials. |
| `rocky_create_fluid_material` | Create a Newtonian or Herschel-Bulkley fluid, including thermal properties, and optionally assign it to SPH. |
| `rocky_create_inlet` | Create a particle inlet with schedule, injection velocity, and repeat period. |
| `rocky_add_inlet_particle` | Add another particle and its mass flow to an existing inlet. |
| `rocky_remove_inlet_particle` | Remove a particle from an existing inlet. |
| `rocky_create_volumetric_inlet` | Fill a box or selected walls with a particle mass at the start. |
| `rocky_create_outlet` | Create an outlet on a surface. |
| `rocky_set_domain` | Set limits, periodicity, periodic bounds, and cylindrical divisions. |
| `rocky_set_simulation_settings` | Duration, timestep, processors, GPU ids, and slicing direction. |
| `rocky_set_output_property` | Turn a standard or module output on before a run. |
| `rocky_set_sph` | Configure SPH: solver model (WCSPH, IISPH, or DFSPH), particle size, kernel, viscosity, surface tension, timestep, and Shepard filters. |
| `rocky_set_sph_boundary` | Set an SPH wall boundary and its contact angle in degrees. |
| `rocky_set_wall_wear` | Set a wall wear model and the Archard volume per joule. |
| `rocky_set_wall_mass` | Set a moving wall's mass and principal inertia. |
| `rocky_set_gravity` | Set the gravity vector on the study physics. |
| `rocky_set_contact_models` | Set contact models and whether the thermal model is on. |
| `rocky_set_wall_properties` | Boundary mass, translation, material and temperature of a wall. |
| `rocky_set_surface_properties` | Size, center and orientation of a surface. |
| `rocky_set_particle_properties` | Shape, material, rolling resistance, aspect ratios. |
| `rocky_set_inlet_properties` | Mass flow, target normal velocity, injection window. |
| `rocky_create_conveyor` | Create a feed or receiving conveyor. |
| `rocky_set_physics` | Gravity and the contact models (adhesion, friction, restitution, …). |
| `rocky_set_sph_settings` | Enable SPH and bind its fluid material. |
| `rocky_create_fluid_inlet` | Create a fluid inlet with a velocity or mass flow. |
| `rocky_set_motion` | Apply a rotation or translation motion to objects. |
| `rocky_set_temperature` | Set a particle inlet, wall, or conveyor temperature in kelvin. |

### Run control

| Tool | Purpose |
|---|---|
| `rocky_run_simulation` | Start the solver (blocking or non-blocking). |
| `rocky_simulation_status` | Progress, time set, results availability. |
| `rocky_wait_for_completion` | Wait for the run to finish. |
| `rocky_stop_simulation` | Stop a running simulation. |
| `rocky_delete_results` | Delete the current results so the next run starts clean. |
| `rocky_extend_simulation` | Add time to the simulation duration. |

### Post-processing

| Tool | Purpose |
|---|---|
| `rocky_get_curve` | Read a time series (`Particles Count`, `Particles Mass Flow In/Out`, …). |
| `rocky_list_curves` | List the curve names on the domain or a selection. |
| `rocky_save_curve` | Write a time series to a CSV file. |
| `rocky_list_grid_functions` | List the available grid functions. |
| `rocky_get_grid_function_stats` | Min/max of a grid function over the time set. |
| `rocky_create_selection` | Create a cylinder or cube selection process. |
| `rocky_create_cube_process` | Create a cube selection process. |
| `rocky_create_property_process` | Filter the elements of a grid function. |
| `rocky_create_eulerian_statistics` | Bin the particles into cells for a cell-wise analysis. |
| `rocky_list_processes` | List user processes and registered objects. |
| `rocky_export_stl` | Export walls to an STL file. |
| `rocky_list_output_properties` | Discover the available curves and output properties. |
| `rocky_get_time_set` | The computed time steps. |
| `rocky_list_geometries` | The imported walls and their bounding box. |
| `rocky_get_geometry_grid_functions` | The grid functions of a geometry and their location. |
| `rocky_export_results` | Export particle shapes, geometry, geometry loads or FEM forces. |
| `rocky_export_geometry_data` | The per-node and per-cell data of a wall. |
| `rocky_export_particle_data` | Per-particle data to CSV, like the official Rocky script. |

### Scripting

| Tool | Purpose |
|---|---|
| `rocky_run_python` | Run arbitrary Python in a persistent session (escape hatch). |
| `rocky_custom_plot` | Render a Matplotlib figure from Python code. |
| `rocky_get_command_history` | What has been run in this session so far. |

### Tool sets

The tools are grouped into six named **tool sets**, published through the
`toolsets://definition` resource that Ansys products use to discover and display the
capabilities of a server:

| Set | Covers |
|---|---|
| `session` | Connection lifecycle and status. |
| `project` | Project and study management. |
| `setup` | Building the DEM study. |
| `simulation` | Running the solver. |
| `post_processing` | Reading and exporting results. |
| `scripting` | Custom Python, plotting and session history. |

Each set carries a `skill` that tells the agent when and how to use it. The tool list of
a set is derived from the tags applied to the registered tools, so a set can never drift
away from the tools it claims to contain.

### Object identifiers

The Rocky API returns opaque proxy objects that an AI cannot reference later. This server
assigns each created object a short, stable identifier — `surface_1`, `particle_1`,
`inlet_1`, `outlet_1`, `wall_1`, `selection_1`, `motion_1` — and accepts those
identifiers in later calls.

---

## A typical session

```
rocky_status
rocky_create_project
rocky_create_material   {name: Granite, density: 2700}                 → material_1
rocky_set_material_interaction {first_material: Default Particles,
                                second_material: Granite, static_friction: 0.6}
rocky_set_physics       {gravity_y: -9.81, normal_force_model: linear_hysteresis}
rocky_create_surface    {kind: circular, radius: 0.3}                   → surface_1
rocky_create_particle   {shape: sphere, sieve_size: 0.05}               → particle_1
rocky_set_size_distribution {particle_id: particle_1, sizes: [0.1, 0.05, 0.025],
                              cumulative_percentages: [100, 75, 20]}
rocky_create_inlet      {surface_id: surface_1, particle_id: particle_1,
                         mass_flow_rate: 1000}                          → inlet_1
rocky_set_domain        {min_values: [-5,-1.5,-1.5], max_values: [5,1.5,1.5]}
rocky_set_simulation_settings {duration: 2, time_interval: 0.1}
rocky_describe_study                                                    → verify the setup
rocky_run_simulation    {non_blocking: false}
rocky_get_curve         {name: "Particles Count"}
rocky_get_curve         {name: "Particles Mass Flow In", unit: "t/h"}
rocky_export_particle_data {path: "C:/work/particle-data.csv"}
rocky_save_project      {path: "C:/work/chute.rocky"}
```

---

## Configuration

Command line flags take precedence over environment variables, which take precedence over
the defaults.

| Flag | Environment variable | Default | Meaning |
|---|---|---|---|
| `--backend` | `ROCKY_MCP_BACKEND` | `auto` | `auto`, `pyrocky` or `mock`. |
| `--rocky-exe` | `ROCKY_MCP_EXE` | auto-detected | Explicit Rocky executable. |
| `--rocky-version` | `ROCKY_MCP_VERSION` | latest | Ansys version code (`261` = 2026 R1). |
| `--rocky-port` | `ROCKY_MCP_PORT` | `18615` | PyRocky RPC port. |
| `--headless` / `--no-headless` | `ROCKY_MCP_HEADLESS` | headless | GUI or headless Rocky. |
| `--no-python-session` | `ROCKY_MCP_PYTHON_SESSION` | enabled | Disable the persistent Python session. |
| `--mock-speed` | `ROCKY_MCP_MOCK_SPEED` | `8.0` | Simulated seconds per wall-clock second (mock only). |
| — | `ROCKY_MCP_WORKDIR` | current directory | Working directory. |

Transport flags come from `ansys-common-mcp`: `--transport stdio|http`,
`--http-host`, `--http-port`, `--http-path`, `--cors-origins`.

---

## Architecture

```
src/ansys_rocky_mcp/
├── server.py            RockyMCP: extends PyAnsysBaseMCP, registers the tools
├── toolsets.py          Tool set definitions published as toolsets://definition
├── context.py           RockyContext: session, config, persistent Python session
├── session.py           RockySession: lazy connection, object registry
├── config.py            RockyConfig: CLI / environment resolution
├── registry.py          ObjectRegistry: stable ids for Rocky API objects
├── clients.py           Detection and registration of the MCP clients
├── cli.py               The command line: server, setup, doctor
├── py.typed             Marker for type checkers
├── _foundation/         The vendored Common MCP foundation (Apache-2.0)
├── backends/
│   ├── base.py          RockyBackend interface + BackendStatus
│   ├── pyrocky_backend.py   Real Rocky via ansys-rocky-core
│   ├── mock_backend.py      In-memory Rocky simulator (project, study, entities)
│   └── mock_entities.py     Mock physics, materials, SPH, collections, conveyors
└── tools/
    ├── session_tools.py     status / connect / disconnect
    ├── project_tools.py     project lifecycle, study description, study info
    ├── setup_tools.py       geometry, conveyors, particles, materials, inlets, domain, solver, SPH, wear, motion
    ├── physics_tools.py     gravity and the contact models
    ├── sph_tools.py         SPH settings and fluid inlets
    ├── run_tools.py         start / poll / wait / stop / extend / delete results
    ├── results_tools.py     curves, grid functions, selections, analysis processes, STL export, Python escape hatch
    ├── geometry_tools.py    geometry listing and grid function export
    └── export_tools.py      output property discovery and result export
```

The tool layer is written against the **Rocky application object** — the same interface
`pyrocky` returns from `RockyClient.api` (`CreateProject`, `GetProject`, `GetVersion`,
…). Both backends expose that interface, so tool code is identical whether a real Rocky
application or the simulator is behind it.

The Rocky method names and signatures used here come from the official
[`ansys/pyrocky`](https://github.com/ansys/pyrocky) type stubs (`src/ansys/rocky/app/*.pyi`)
and the upstream `examples/basic_examples/` scripts. The study-building patterns follow the
official [`ansys/rocky-modules-scripts`](https://github.com/ansys/rocky-modules-scripts)
collection, which is the Ansys reference for scripting a Rocky study.

### The vendored foundation

`src/ansys_rocky_mcp/_foundation/` holds the five modules of
[`ansys-common-mcp`](https://github.com/ansys/pyansys-common-mcp) that the server uses,
copied verbatim so the package can be installed on its own. They keep the upstream
Apache-2.0 license; see [`NOTICE`](NOTICE). The directory is excluded from the formatter so
it stays diffable against the upstream project.

---

## Development

```bash
.venv/Scripts/python.exe -m pytest tests/ -q
.venv/Scripts/python.exe -m ruff check src tests
.venv/Scripts/python.exe -m ruff format src tests
```

The test suite covers the mock backend physics, every tool, the configuration and CLI
handling, the persistent Python session, and a **real MCP handshake over `stdio`** with
the server running as a subprocess.

### Guard scripts

| Script | Purpose |
|---|---|
| `scripts/audit_api_calls.py` | Cross-checks every Rocky API call in `tools/` against the upstream `ansys/pyrocky` type stubs. Exits non-zero on an unknown method. Needs network access for the first run. |
| `scripts/register_clients.py` | Registers the server with Claude Code, Claude Desktop, Cursor and Codex. Idempotent; backs up each config file first; `--verify` reports the state of every client. |

```bash
.venv/Scripts/python.exe scripts/audit_api_calls.py
.venv/Scripts/python.exe scripts/register_clients.py --backend mock
```

A GitHub Actions workflow runs the tests on Python 3.12 and 3.13, lints, audits
the Rocky API calls, checks that the committed API index is current, and builds
and checks the distributions.

`data/rocky_api_methods.json` is the committed index of the upstream Rocky API
(1703 method names across 141 classes), generated from the `ansys/pyrocky` stubs.
`tests/test_api_surface.py` uses it to assert that every Rocky call exists
upstream **and that each mock class only exposes methods its upstream
counterpart has** — the check that catches a mock masking an invalid call. It
runs offline, in well under a second.

The audit script exists because the mock backend can hide a call that does not exist in
the real Rocky API. The mock deliberately does **not** expose methods the real API lacks,
so the two cannot drift apart silently.

---

## Limitations

- **The `pyrocky` backend has not been executed against a live Ansys Rocky installation**
  in this repository's development environment, because no Ansys software is installed
  there. It is written against the authoritative Rocky API surface, and it fails loudly
  with an actionable message when Rocky is absent. Expect to shake out version-specific
  differences on the first run against a real installation.
- The mock backend models bulk transport, not particle–particle contact mechanics. It is
  a simulator for interface exploration and testing, **not** a DEM solver.
- Export covers particle shapes, geometry, geometry loads, FEM forces and wall STL. The
  remaining export toolkit entries (`ExportHTC`, `ExportGeometryLoadsMultiTime`) are not
  exposed as tools.

### An API detail worth knowing

In the Rocky API the **user process collection belongs to the project, not the study** —
`project.GetUserProcessCollection()`, never `study.GetUserProcessCollection()`. The same
split shows up elsewhere: `study.GetSolver()` returns the simulator run that owns
`SetSimulationDuration`, MPI settings live behind `solver.GetMpiSettings()` rather than on
the solver itself, and surfaces take a *sequence* for `SetCenter` while cylinder selection
processes take three separate scalars. Getting these wrong fails only against a real
installation, which is exactly why `scripts/audit_api_calls.py` exists.

## License

MIT — see [LICENSE](LICENSE).
