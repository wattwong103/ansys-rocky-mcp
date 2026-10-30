"""Command line reference

```
ansys-rocky-mcp [command] [flags]
```

Running the command with no arguments starts the MCP server over `stdio`,
which is what an MCP client launches.

---

## `ansys-rocky-mcp` — the server

| Flag | Default | Meaning |
|---|---|---|
| `--transport {stdio,http}` | `stdio` | Transport protocol. |
| `--http-host HOST` | `127.0.0.1` | Host for the HTTP transport. |
| `--http-port PORT` | `8080` | Port for the HTTP transport. |
| `--http-path PATH` | FastMCP default | Path of the HTTP endpoint. |
| `--cors-origins ORIGINS` | none | Comma-separated allowed origins. |
| `--backend {auto,pyrocky,mock}` | `auto` | Which backend drives the tools. |
| `--rocky-exe PATH` | auto-detected | Explicit path to the Rocky executable. |
| `--rocky-version CODE` | newest | Ansys version code, for example `261` for 2026 R1. |
| `--rocky-port PORT` | `18615` | Port of the PyRocky RPC server. |
| `--headless` / `--no-headless` | headless | Whether Rocky shows a window. |
| `--no-python-session` | session on | Disable the persistent Python session. |
| `--mock-speed FACTOR` | `8.0` | Simulated seconds per wall-clock second. |

### Backends

| Backend | Behaviour |
|---|---|
| `auto` | Use a real Rocky when one is installed, otherwise fail with an actionable error. Never silently simulates. |
| `pyrocky` | Always use a real Rocky application. |
| `mock` | Use the built-in simulator. Every response is tagged `simulated: true`. |

---

## `ansys-rocky-mcp setup` — register the clients

Detects every installed MCP client and adds the server to it. Idempotent;
backs up every file it touches; refuses to rewrite a configuration it cannot
parse.

| Flag | Default | Meaning |
|---|---|---|
| `--backend {auto,pyrocky,mock}` | `mock` | Backend the registered server should use. |
| `--python PATH` | current interpreter | Interpreter that runs the server. |
| `--remove` | — | Remove the server from every client instead. |

---

## `ansys-rocky-mcp doctor` — check the environment

Prints the Python version, which optional packages are installed, whether
Ansys Rocky was found, and the registration state of every client. It
changes nothing.

---

## Environment variables

Every setting can also come from the environment, which is useful when a
client launches the server with a fixed command.

| Variable | Default | Meaning |
|---|---|---|
| `ROCKY_MCP_BACKEND` | `auto` | `auto`, `pyrocky` or `mock`. |
| `ROCKY_MCP_EXE` | auto-detected | Path to the Rocky executable. |
| `ROCKY_MCP_VERSION` | newest | Ansys version code. |
| `ROCKY_MCP_PORT` | `18615` | PyRocky RPC port. |
| `ROCKY_MCP_HEADLESS` | `true` | Launch Rocky without a window. |
| `ROCKY_MCP_PYTHON_SESSION` | `true` | Enable the persistent Python session. |
| `ROCKY_MCP_LAUNCH_TIMEOUT` | `300` | Seconds to wait for Rocky to start. |
| `ROCKY_MCP_CONNECT_TIMEOUT` | `30` | Seconds to wait when attaching. |
| `ROCKY_MCP_MOCK_SPEED` | `8.0` | Simulated seconds per wall-clock second. |
| `ROCKY_MCP_WORKDIR` | current directory | Working directory. |

Command line flags win over environment variables, which win over the
defaults.

---

## Examples

```bash
# Start with the simulator, for learning the interface.
ansys-rocky-mcp --backend mock

# Start with a real Rocky, headless, on a specific Ansys release.
ansys-rocky-mcp --backend auto --headless --rocky-version 261

# Serve over HTTP so a remote client can reach it.
ansys-rocky-mcp --backend mock --transport http --http-port 8080

# Register every client for a real Rocky.
ansys-rocky-mcp setup --backend auto

# Take the server back out of every client.
ansys-rocky-mcp setup --remove
```
