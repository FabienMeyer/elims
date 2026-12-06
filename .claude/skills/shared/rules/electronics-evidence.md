# Electronics evidence

Apply this rule when the approved change has the `hardware` factor or changes
KiCad, SPICE, fabrication, assembly, or electronic-component artifacts.

## Source hierarchy

Use manufacturer datasheets, errata, application notes, and safety standards as
primary sources. Record the document title, manufacturer, revision or date,
page or section, and the exact design claim it supports. Distributor pages may
support availability and ordering data, but not electrical limits when a
manufacturer source exists. Mark missing, conflicting, or inaccessible source
material as unverified; never fill a limit from memory.

For sourcing, prefer DigiKey as the first distributor and Mouser as the second.
Record both distributor SKUs when available, but keep the manufacturer part
number as the component identity. Use PCBWay as the primary fabrication and
assembly target and JLCPCB as the fallback. Do not silently substitute a part
to satisfy distributor or assembler stock; verify electrical, package,
footprint, lifecycle, and assembly compatibility and record the substitution.

## Required design evidence

Keep evidence proportional to the circuit, but cover every applicable item:

- requirements-to-net, component, footprint, constraint, and test mapping;
- power tree, current budget, voltage and power derating, startup, sequencing,
  protection, grounding, and return-current paths;
- interface logic levels, timing, signal integrity, termination, and EMC/ESD;
- schematic annotation, pin types, no-connect intent, and ERC disposition;
- footprint source, package variant, pin-one orientation, courtyard, connector
  mechanics, height, polarity, and assembly constraints;
- PCB stack-up, impedance assumptions, creepage, clearance, copper current,
  thermal paths, placement, routing, planes, test points, and DRC disposition;
- SPICE model provenance, model limitations, corner cases, tolerances, initial
  conditions, convergence settings, expected measurements, and result files;
- BOM manufacturer part numbers, lifecycle and sourcing risks, alternates, and
  consistency among symbol, footprint, value, and ordering data;
- fabrication and assembly outputs, board house constraints, and a visual
  inspection of plotted layers and component placement.

Do not claim EMC, thermal, high-voltage, RF, functional-safety, or regulatory
compliance from ERC, DRC, or simulation alone. Those checks are evidence about
their modeled scope only.

## Reproducible checks

Prefer repository-pinned commands and configuration. When available, record
the exact version and run the applicable `kicad-cli` ERC, DRC, schematic/PCB
plot, Gerber, drill, position, and BOM commands. Run ngspice or the approved
simulator non-interactively with committed models and control files. Preserve
machine-readable reports outside generated build directories when the workflow
requires durable evidence.

If a required executable, model, proprietary library, field measurement, or
physical specimen is unavailable, do not substitute a visual guess. Record the
check as blocked or limited and identify the exact evidence needed.

On Windows, check `kicad-cli` on `PATH` first, then supported installations
under `C:\Program Files\KiCad\<version>\bin\kicad-cli.exe`. Prefer the newest
installed compatible major version and record the resolved executable path.
For local batch simulation, prefer
`C:\Tools\ngspice\Spice64\bin\ngspice_con.exe`; the sibling `ngspice.exe` is
the Windows GUI build and can detach instead of returning batch output to the
calling process. Fall back to `ngspice` on `PATH` on other machines.

Generated manufacturing files are not the editable source of truth. Do not
hand-edit KiCad S-expression files or generated outputs unless the toolchain
and repository explicitly support that operation and the result is reopened,
visually inspected, and checked by KiCad.

## Placement and routing MCP

The local `kicad` MCP uses `blwfish/kicad-mcp` from its stable `main` branch.
Call its usage-guidance tool before a design session. Search KiCad libraries
instead of guessing symbol or footprint identifiers. Use placement suggestions
followed by the placement audit, then FreeRouter for non-trivial routing. Do not
run concurrent mutating calls against the same schematic or PCB, including from
separate agent sessions. Rerun KiCad DRC after routing and review critical,
power, analog, clock, differential, high-current, isolation, and return-current
paths manually before accepting the layout.

The current Windows pilot is pinned to MCP commit
`0b1a3b76d6653205f9176184b05d56adbcd932b0`, FreeRouter 2.2.3, and portable
Temurin Java 25 under `C:\Tools`. The upstream server needs a local compatibility
patch to resolve the versioned KiCad 10 installation. Treat an MCP update as a
toolchain change: review it, rerun its tests, and repeat a disposable-board
placement/routing smoke test before using it on a deliverable board.

## Independent verification

The verifier must not rely on the designer's conclusions. Rebuild the
requirements and datasheet matrix from primary sources, inspect schematic and
layout artifacts directly, rerun available checks, and compare generated
outputs with the reviewed source revision. Rank findings as:

- `critical`: credible risk of injury, fire, destructive overvoltage/current,
  unsafe isolation, or a manufacturing output that can systematically damage
  hardware;
- `high`: likely functional failure, wrong pinout/package/orientation, violated
  absolute maximum, or missing required protection;
- `medium`: real reliability, manufacturability, signal-integrity, thermal,
  sourcing, or testability defect requiring correction;
- `low`: optional improvement that does not prevent approval.

Human acceptance for hardware must include the approved physical inspection or
bench procedure. Simulation and file review do not replace it.
