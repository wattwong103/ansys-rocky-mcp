# Documentation

| Guide | What it covers |
|---|---|
| **[Getting started](getting-started.md)** | Install, register with your client, first session |
| **[User guide](user-guide.md)** | Building a study, running it, reading the results |
| **[Tool reference](tool-reference.md)** | All 49 tools with their parameters (generated from the code) |
| **[Prompt library](prompts.md)** | Ready-made prompts for common tasks |
| **[Command line](cli.md)** | Every flag, and the environment variables |
| **[Troubleshooting](troubleshooting.md)** | What to do when something does not work |
| **[Client setup](mcp-clients.md)** | Manual configuration for each MCP client |
| **[Design notes](design/)** | Why the package is built the way it is |

---

## Which one do I need?

| I want to… | Read |
|---|---|
| Get it running for the first time | [Getting started](getting-started.md) |
| Know what a tool does | [Tool reference](tool-reference.md) |
| Build a DEM study | [User guide](user-guide.md) |
| Find a prompt to copy | [Prompt library](prompts.md) |
| Fix an error | [Troubleshooting](troubleshooting.md) |
| Pass a flag | [Command line](cli.md) |
| Configure a client by hand | [Client setup](mcp-clients.md) |
| Understand a design decision | [Design notes](design/) |

---

## How the documentation is maintained

The [tool reference](tool-reference.md) is **generated** from the registered
tools, so it can never drift from the code:

```bash
python scripts/generate_tool_reference.py          # regenerate it
python scripts/generate_tool_reference.py --check  # fail if it is out of date
```

The CI workflow runs the `--check` form, so a tool changed without
regenerating the reference fails the build.

The Rocky API surface is checked the same way: `scripts/audit_api_calls.py`
cross-checks every call the tools make against the upstream `ansys/pyrocky`
type stubs, and the committed index in `data/rocky_api_methods.json` is
verified to be current.
