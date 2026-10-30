# 0.4.0 design — standalone packaging and one-command setup

**Date:** 2026-10-30
**Goal:** make `ansys-rocky-mcp` usable on its own, so a user can install it and
have it working in their AI client with as little effort as possible.

## Problem

At 0.3.0 the server was correct but not convenient:

1. It depended on `ansys-common-mcp` and `ansys-rocky-core`, two other Ansys
   distributions. Installing it meant resolving the `ansys` namespace packages
   and a Python 3.12+ interpreter.
2. `matplotlib` was a hard dependency although only one optional tool needs it.
3. Configuring an MCP client meant hand-editing JSON or TOML in five different
   places, each with its own format and path.
4. The client-registration code lived in `scripts/`, so it did not ship with the
   package: a user who installed the package could not run it.

## Decision

**Zero Ansys dependencies, one-command setup.** Chosen over keeping the
dependencies (still not standalone) and over shipping a native executable
(largest effort, platform-specific, and Python is a hard requirement for the
PyRocky backend anyway).

## Design

### 1. Vendored foundation

The four modules of `ansys-common-mcp` that the server uses — `context.py`,
`helpers.py`, `logging_config.py`, `server.py`, `tools.py` — are copied verbatim
into `src/ansys_rocky_mcp/_foundation/`, with only the internal import paths
rewritten. They are Apache-2.0 licensed by Ansys; the license text is kept in
the vendored directory and the attribution is recorded in `NOTICE`.

`ansys-rocky-core` is **not** vendored: it is the client for a real Rocky
application and is only useful with one installed.

### 2. Dependency layout

| Requirement | Kind | Why |
|---|---|---|
| `fastmcp` | core | The MCP framework itself. |
| `numpy` | core | Array handling in the simulator and the exports. |
| `pydantic-settings` | core | Settings resolution. |
| `ansys-rocky-core` | extra `rocky` | Only needed to drive a real Rocky application. |
| `matplotlib` | extra `plot` | Only needed by `rocky_custom_plot`. |

The default install therefore pulls in **no Ansys package at all**, and the
simulator backend works out of the box.

### 3. Graceful degradation

The real backend imports `ansys.rocky.core` lazily, inside the methods that
need it. When the package is missing, the error names the exact install
command (`pip install ansys-rocky-mcp[rocky]`) instead of a traceback. The
same applies to `rocky_custom_plot` and `matplotlib`.

`ansys_rocky_mcp` itself must never import `ansys.common` or
`ansys.rocky.core` at module level. A test asserts this in a clean
subprocess.

### 4. Client registration moves into the package

`ansys_rocky_mcp/clients.py` detects and registers the server with

- Claude Desktop (`%APPDATA%/Claude/claude_desktop_config.json`)
- Claude Code (`claude mcp add --scope user`)
- MiniMax Code (`~/.minimax/mcp.json`)
- Codex (`~/.codex/config.toml`)
- Cursor (`%APPDATA%/Cursor/User/settings.json`)

It is idempotent, backs up every file it touches, refuses to rewrite a
JSONC file it cannot parse, and can report the state without changing
anything. `scripts/register_clients.py` becomes a thin wrapper so the
existing workflow keeps working.

### 5. Command line

```
ansys-rocky-mcp              # run the MCP server (stdio)
ansys-rocky-mcp setup        # register with every detected client
ansys-rocky-mcp doctor       # report python, optional deps, clients, Rocky
```

`setup` prints what it changed, and `doctor` prints what a user needs to
know before the first session.

### 6. Testing

- A subprocess test asserts the package imports with no Ansys package present.
- Unit tests cover the client detection and the file edits, using a temporary
  home directory.
- The existing suite, the Rocky API audit and the stdio handshake are
  unchanged.

## Non-goals

- Shipping a native executable.
- Vendoring `ansys-rocky-core`.
- Publishing to PyPI (the package is prepared for it; publishing is a separate,
  externally visible step).
