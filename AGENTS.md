# AGENTS.md

Guidance for AI agents working in this repository.

## What this is

`ansys-rocky-mcp` is a Model Context Protocol server for Ansys Rocky, the
discrete element method solver. It exposes 49 tools across six tool sets and
follows the extension pattern of the official PyAnsys MCP servers.

The Common MCP foundation it builds on is **vendored** into
`src/ansys_rocky_mcp/_foundation/`, so the package installs with no other
Ansys distribution. Do not re-introduce a dependency on `ansys-common-mcp`.

## Ground rules

- **Never break the standalone property.** No `ansys.*` module may be
  imported at module level. `ansys-rocky-core` is imported lazily inside the
  functions that need it. A test asserts this; keep it passing.
- **Never let the mock be more permissive than the real API.** A mock method
  that the real Rocky does not have hides a broken call. The mock classes
  mirror the upstream classes one to one.
- **Never report simulated numbers as solver output.** Every response
  carries `backend` and `simulated`; do not strip them.
- **Do not edit `docs/tool-reference.md` by hand.** It is generated; run
  `python scripts/generate_tool_reference.py`.
- **Do not reformat `src/ansys_rocky_mcp/_foundation/`.** It is vendored
  third-party code, kept verbatim so it can be diffed against upstream. Ruff
  excludes it.

## Working on the tools

1. Write the tool in the matching module under `src/ansys_rocky_mcp/tools/`.
2. Tag it with a tool set from `ansys_rocky_mcp.toolsets` and register it in
   that module's `register()`.
3. Add the corresponding mock class, mirroring the upstream Rocky class. The
   class name should be `Mock` + the upstream name, and it belongs in
   `backends/mock_entities.py` when it is a new entity, or in
   `backends/mock_backend.py` when it belongs to the project or the study.
4. Add the class to `MOCK_MIRRORS` in `tests/test_api_surface.py` and the
   methods it invents to `MOCK_ONLY`.
5. Write the test.
6. Regenerate the tool reference and the API index:

```bash
python scripts/generate_tool_reference.py
python scripts/audit_api_calls.py --write-index
```

## Checking a Rocky API call against upstream

The Rocky API is documented by the type stubs in `ansys/pyrocky`
(`src/ansys/rocky/app/*.pyi`) and by the official scripts in
`ansys/rocky-modules-scripts`. When you add a call:

```bash
# The audit tells you which upstream class owns a method.
python scripts/audit_api_calls.py
```

A method that is not in the stubs may still exist at runtime, inherited from
a base class the stubs only reference (`KAGrid`, `SciApiProcessElementItem`).
Those belong in `INHERITED` in `scripts/audit_api_calls.py`, with a comment
saying which base class provides them and where the official script uses
them. Do not add a method to `INHERITED` on a guess.

If you cannot confirm a call, do not ship it. Dropping one tool is better
than shipping a tool that breaks against a real Rocky.

## Checks before you finish

```bash
python -m pytest tests/ -q
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python scripts/audit_api_calls.py
python scripts/generate_tool_reference.py --check
```

## Layout

```
src/ansys_rocky_mcp/
├── server.py            RockyMCP: extends PyAnsysBaseMCP, registers the tools
├── toolsets.py          The tool set definitions published as toolsets://definition
├── context.py           The application context (session, config, history)
├── session.py           The Rocky session: lazy connection, object registry
├── config.py            CLI and environment resolution
├── registry.py          Stable identifiers for the Rocky API objects
├── clients.py           Detection and registration of the MCP clients
├── cli.py               server | setup | doctor
├── _foundation/         The vendored Common MCP foundation (Apache-2.0)
└── backends/
    ├── base.py          The RockyBackend interface
    ├── pyrocky_backend.py   The real solver
    ├── mock_backend.py      The simulator: project, study, entities
    └── mock_entities.py     The simulator: physics, materials, SPH, collections
```

## Releasing

1. Bump the version in `pyproject.toml` and `src/ansys_rocky_mcp/__init__.py`.
2. Add a `CHANGELOG.md` entry.
3. `python -m build` and `python -m twine check dist/*`.
4. Commit. Publishing is a separate, explicitly approved step.
