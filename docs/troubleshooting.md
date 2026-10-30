# Troubleshooting

---

## The server does not appear in my AI client

**1. Did you run the setup command?**

```bash
ansys-rocky-mcp setup
ansys-rocky-mcp doctor
```

The doctor output lists every client and whether it has the server.

**2. Did you restart the client?** MCP servers are read at start-up. Close
and reopen your client after the setup.

**3. Claude Desktop only.** It rewrites its own configuration file when it
exits, so an entry added while it was running is lost. Close Claude Desktop
completely, run `ansys-rocky-mcp setup`, then start it again.

**4. Check the configuration by hand.** The server entry should look like
this:

```json
{
  "mcpServers": {
    "ansys-rocky": {
      "command": "/full/path/to/python",
      "args": ["-m", "ansys_rocky_mcp", "--backend", "mock"]
    }
  }
}
```

See [client setup](mcp-clients.md) for the exact location in each client.

---

## "No Ansys Rocky application is connected yet"

The tools need a live session. Either call `rocky_connect`, or start the
server with the simulator:

```bash
ansys-rocky-mcp --backend mock
```

---

## "Ansys Rocky was not detected on this machine"

The `auto` backend looks for a local Ansys installation and refuses to fall
back to simulation silently, because a simulated result presented as solver
output is worse than no result.

To use the simulator, start the server with `--backend mock`.

To use a real Rocky, install Ansys Rocky 2024 R2 or newer and make sure
`AWP_ROOT242` (or newer) points at it, then re-run the setup command with
`--backend auto`.

---

## "The 'ansys-rocky-core' package is not installed"

The real-solver backend needs the Rocky client library. It is an optional
extra, because most people who install the server only want the simulator:

```bash
pip install ansys-rocky-mcp[rocky]
```

---

## "Matplotlib is not installed"

Only the plotting tool needs it:

```bash
pip install ansys-rocky-mcp[plot]
```

---

## Everything says `"simulated": true`

That is the simulator backend reporting honestly. Switch to the real solver
once Ansys Rocky is installed:

```bash
ansys-rocky-mcp setup --backend auto
```

---

## The simulation takes too long, or the call times out

Do not block the conversation. Start the run in the background and poll it:

```
rocky_run_simulation {non_blocking: true}
rocky_simulation_status
```

If your client has a tool timeout, raise it. In the Codex configuration the
relevant values are `startup_timeout_sec` and `tool_timeout_sec`.

For a long run, also reduce the stored output:

```
rocky_set_simulation_settings {duration: 60, time_interval: 1.0}
```

A smaller `time_interval` means more output steps and a slower run.

---

## Rocky will not launch

Try these in order:

1. **Headless mode.** A Rocky application with no display cannot start on a
   headless machine. The server launches headless by default; pass
   `--headless` explicitly if you are unsure.
2. **Check the installation.** `ansys-rocky-mcp doctor` lists the Ansys
   versions it can see.
3. **Check the licence.** Rocky needs a licence that includes the DEM module.
4. **Attach instead of launching.** If Rocky is already running, start the
   server and call `rocky_connect` with `mode: "attach"`.

---

## The results look wrong

**Check the domain.** Particles that leave the domain disappear from the
count. Make the domain long enough for the transit time at the inlet
velocity.

**Check the material flow rate.** The particle count follows the mass flow
rate and the particle mass, so a sieve size that is too large gives very few
particles.

**Check the units.** `rocky_set_inlet_properties` and `rocky_create_inlet`
take a `unit` argument; `t/h` and `kg/s` differ by a factor of 3.6.

**Confirm the study.** `rocky_describe_study` returns everything that was
set, including anything that was not what you expected.

**Read the history.** `rocky_get_command_history` shows exactly which tools
ran and in which order.

---

## A tool says the study has no results

Curves and exports need a finished run. Run the simulation to completion
first; `rocky_simulation_status` reports `has_results`.

---

## How do I uninstall?

Remove the server from the clients:

```bash
ansys-rocky-mcp setup --remove
```

Then uninstall the package:

```bash
pip uninstall ansys-rocky-mcp
```

Every configuration file the setup command touched has a `.bak` next to it,
so a manual entry can always be removed by hand.

---

## Reporting a problem

Please include:

- the output of `ansys-rocky-mcp doctor`,
- the client and its version,
- whether the backend was `mock` or `pyrocky`,
- the tool calls that failed, which `rocky_get_command_history` gives you.
