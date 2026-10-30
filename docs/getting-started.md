# Getting started

Ten minutes from nothing to a running Ansys Rocky study driven by your AI
assistant.

---

## 1. What you need

| | |
|---|---|
| **Required** | Python 3.12 or newer |
| **Optional** | Ansys Rocky 2024 R2 or newer, for the real solver |
| **Optional** | Matplotlib, for the plotting tool |

You do **not** need Ansys installed to try the server. It ships with a
built-in Rocky simulator that models bulk transport, so you can build a study,
run it and read results immediately. Every response tells you which backend
produced it (`"backend": "mock"` or `"backend": "pyrocky"`), and the AI is
instructed to say when numbers are simulated.

---

## 2. Install

```bash
pip install ansys-rocky-mcp
```

That is the whole installation. The package has no dependency on any other
Ansys distribution.

To drive a **real** Ansys Rocky application, add the extra:

```bash
pip install ansys-rocky-mcp[rocky]
```

---

## 3. Register it with your AI client

```bash
ansys-rocky-mcp setup
```

This detects Claude Code, Claude Desktop, MiniMax Code, Cursor and Codex,
and adds the server to each one. It is safe to run again at any time.

Check what happened:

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

> **Claude Desktop:** it rewrites its own configuration when it exits, which
> drops an entry added while it was running. Close Claude Desktop, run
> `ansys-rocky-mcp setup`, then start it again.

Restart your AI client afterwards so it picks up the new server.

---

## 4. Your first session

Ask your assistant something like:

> Build a Rocky DEM study of a chute: a circular inlet 0.3 m in radius feeding
> 50 mm spheres at 1000 t/h, a 10 m long domain, gravity in Y, and run it for
> 2 seconds. Then tell me how many particles are in the domain at the end.

The assistant will call the tools in order — project, surface, particle,
inlet, domain, solver — then run it and read the curve back.

Because the tools are stateful, the assistant can be asked follow-up
questions about the same study:

> What is the particle count halfway through the run?

> Save the project to `C:/work/chute.rocky`.

---

## 5. Which backend am I on?

The first thing every session reports is the backend:

```json
{
  "backend": "mock",
  "simulated": true,
  "connected": true,
  "rocky_available": false
}
```

| `backend` | Meaning |
|---|---|
| `mock` | The built-in simulator. Numbers are physically consistent but **not** solver output. |
| `pyrocky` | A real Ansys Rocky application. The numbers are solver output. |

If you have Ansys Rocky installed, switch to it:

```bash
ansys-rocky-mcp setup --backend auto
```

`auto` uses a real Rocky when it is installed and falls back to an
actionable error — never to silent simulation — when it is not.

---

## 6. Where to go next

| Guide | What it covers |
|---|---|
| [User guide](user-guide.md) | Building a study, running it, reading the results |
| [Tool reference](tool-reference.md) | All 49 tools, generated from the code |
| [Prompt library](prompts.md) | Ready-made prompts for common tasks |
| [Command line](cli.md) | Every flag of `ansys-rocky-mcp` |
| [Troubleshooting](troubleshooting.md) | What to do when something does not work |
| [Client setup](mcp-clients.md) | Manual configuration for each client |
