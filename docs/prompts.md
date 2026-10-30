# Prompt library

Starting points you can paste into your AI assistant. The assistant has the
tools; these prompts give it a clear goal.

---

## Before anything else

> Use the Ansys Rocky MCP server. First call `rocky_status` and tell me which
> backend is active and whether the results will be simulated or computed by a
> real Rocky solver.

> Read `rocky_describe_study` and summarise what this study contains: the
> geometry, the particles, the inlets and outlets, the physics and the solver
> settings.

---

## Building a study

> Build a Rocky DEM study of a chute:
>
> - a circular inlet, radius 0.3 m, at the origin
> - 50 mm spherical particles, density 2650 kg/m3
> - an inlet flow rate of 1000 t/h
> - a rectangular outlet 3 × 3 m, 5 m downstream
> - a domain 10 m long, 3 m wide and 3 m high
> - gravity of -9.81 m/s2 in Y
> - a two second run with 0.1 s output steps
>
> Create the elements, then call `rocky_describe_study` and show me the result
> before running anything.

> Add a size distribution to the particle: 25 mm, 50 mm and 100 mm sieves with
> 20 %, 75 % and 100 % cumulative finer.

> Set the physics for a granular chute: linear hysteresis normal force, a
> constant restitution model, type 3 rolling resistance and an elastic Coulomb
> tangential force. Tell me the valid values for each model first.

> Create a granite material with density 2700 kg/m3, Young's modulus 50 GPa
> and Poisson's ratio 0.25, and set the friction against the default particle
> material to 0.6 static and 0.45 dynamic with a restitution of 0.15.

> Import the geometry `C:/work/chute.stl` as a wall, give it a boundary mass of
> 100 kg and assign it the steel material.

> Add a receiving conveyor 2 m long and 1 m wide with a belt speed of 2 m/s.

---

## Running and monitoring

> Run the simulation in the background and poll it until it finishes. Report
> the progress as you go, then summarise the final state.

> Run the simulation, then tell me the particle count, the inlet mass flow and
> the outlet mass flow at the last time step.

> Run it again for 20 seconds and check whether any mass reaches the outlet.

---

## Reading the results

> Which curves does this solver report? Read the particle count and the inlet
> mass flow over the whole run.

> Show me the maximum and minimum velocity over the time set, step by step.

> Restrict the analysis to a 1 m cube at the centre of the domain and report
> the particle count there over time.

> Compare the particle count in the domain with the count in the lower half of
> the domain.

> Plot the particle count against time and annotate the point where the
> count stops growing.

---

## Exporting

> Export the per-particle data of the whole run to `C:/work/particles.csv`,
> including the velocity grid function.

> Export the boundary data of the imported wall to `C:/work/boundary.csv`.

> Export the particle shape as an STL to `C:/work/particle.stl`.

> Save the project to `C:/work/chute.rocky`.

---

## Cell-wise analysis

> Create a property filter on the "Particle Group" grid function that keeps
> group 1, and an Eulerian statistics process with 10 × 10 × 10 divisions.

> Binning the particles into 10 × 10 × 10 cells, report the mass in each cell
> along the X axis.

---

## Troubleshooting a study

> The particle count stops growing well before the end of the run. Check the
> domain, the transit time and the inlet velocity, and tell me what to change.

> The inlet mass flow does not match the requested value. Check the units and
> the particle mass.

> Review everything that has been run in this session with
> `rocky_get_command_history`, and point out anything that looks wrong.

> Export the study to a file and list every element with its class and its
> key parameters, so I can check it by hand.

---

## Tips for prompting well

- **Name the goal, not the steps.** "Study of a chute with 1000 t/h of 50 mm
  gravel" beats a list of tool names; the assistant already knows the tools.
- **Ask it to confirm before running.** "Show me the setup first" saves a
  long simulation that was wrong from the start.
- **Ask for the units.** Rocky is unit-sensitive, and the assistant will
  otherwise pick a default.
- **Ask it to discover, not guess.** "Which curves are available?" is answered
  from the solver; a made-up curve name is not.
- **Keep the study in one conversation.** The tools are stateful, so the
  assistant needs the history.
