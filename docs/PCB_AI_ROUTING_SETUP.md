# OpenCode and PCB tooling

Ported from `../elbrewtor` for Ellora. `opencode.json` defines primary agents
`build`, `plan`, `research` and read-only `hw-fw-research` / `scientist`
subagents. `AGENTS.md` supplies Ellora context. `.opencode/commands/pcb/` and
`.opencode/skills/pcb-routing/` supply the PCB commands and workflow.

## Design review with kicad-happy

Ellora includes the 11 skills from
[kicad-happy v3.0.2](https://github.com/aklofas/kicad-happy/tree/6b9767e19979cdef91631573753b1547efdbeab9/skills)
in `.agents/skills/`, with their MIT license. An ordinary clone includes
the scripts and reference files. Open the clone as a trusted project in Codex
or OpenCode 2. For example, ask Codex `$kicad review the Ellora schematic`
or use `@kicad` in OpenCode. The core analyzers require Python 3.10 or newer.

Use the review findings alongside the native KiCad checks. For placement and
routing changes, use Ellora's candidate workflow below.

## Model configuration

The ignored `.opencode/opencode.json` has the source project's model choices:

| Agent | Model |
| --- | --- |
| Default, research, hw-fw-research, scientist | `azure-assert-anthropic/claude-opus-5-5` |
| build | `azure-assert-eastus2/gpt-5.3-codex` |
| plan | `azure-assert-eastus2/gpt-6-astra` |

For a fresh clone, copy `.opencode/opencode.local.example.json` to
`.opencode/opencode.json` and fill in available provider/model IDs. Credentials
and provider definitions come from your existing user-level OpenCode setup.
The source scientist request header is preserved; V2 currently retains agent
request overlays but does not send them. Any required active headers belong in
provider/model settings. See the [V2 agent docs](https://opencode.ai/v2/docs/agents).

## Local toolchain

- KiCad 10 CLI: `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`.
- Native `pcbnew`: KiCad's bundled Python, separate from the KRT environment.
- KiCadRoutingTools: `~/.local/share/kicad-routing-tools/KiCadRoutingTools`,
  tag `v0.24.3`; the existing machine-wide checkout is reused.
- Ellora-local `.venv-krt`: Python 3.12, dependencies pinned in
  `scripts/pcb_ai/requirements.txt` from elbrewtor's working environment.

On a new machine, install KiCad and Python 3.12, then:

```sh
git clone --branch v0.24.3 --depth 1 https://github.com/drandyhaas/KiCadRoutingTools.git ~/.local/share/kicad-routing-tools/KiCadRoutingTools
```

The existing KRT checkout also contains its built native router. For a new
checkout, run `python3.12 build_router.py --tag v0.24.3` inside that checkout,
then run `scripts/pcb_ai/setup_env.sh` from Ellora. Python dependencies alone
do not build the native router. See the KRT README for local-build options.

Overrides: `KRT_HOME`, `KRT_VENV`, `KICAD_CLI`, `KICAD_PYTHON`,
`PCB_OUTPUT_DIR`; `setup_env.sh` also accepts `PYTHON`. Shell wrappers resolve
paths from the repository root. Default outputs are ignored under
`kicad/candidates/reports/`.

Datasheet conversion uses its own local environment:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r docs/datasheets/requirements.txt
.venv/bin/python docs/datasheets/prepare_docs.py docs/datasheets/<component>.pdf
```

## Commands

Run from OpenCode in this repository:

```text
/pcb/check-env
/pcb/make-candidate <name>
/pcb/inspect [board.kicad_pcb]
/pcb/render [board.kicad_pcb] [out.png]
/pcb/drc [board.kicad_pcb] [out.json]
/pcb/route-candidate <input.kicad_pcb> <output.kicad_pcb> <net1> [net2 ...]
/pcb/drc-compare <baseline.json> <candidate.json>
```

Quote arguments containing spaces. Routing forwards the entire argument list.
Commands execute the corresponding wrappers in `scripts/pcb_ai/`.

Candidate creation copies the board, matching project and schematic, optional
custom rules, worksheet, library tables, `.pretty` footprints, symbols and 3D
models. It refuses to overwrite an existing candidate directory.

Example workflow (select actual nets after component placement and outline):

```sh
scripts/pcb_ai/check_env.sh
scripts/pcb_ai/make_candidate.sh kicad trial-01
scripts/pcb_ai/inspect_board.py kicad/candidates/trial-01/ellora.kicad_pcb
scripts/pcb_ai/run_drc.sh kicad/candidates/trial-01/ellora.kicad_pcb kicad/candidates/reports/baseline.json
scripts/pcb_ai/route_candidate.sh kicad/ellora.kicad_pcb kicad/candidates/trial-01/ellora.kicad_pcb '<net1>' '<net2>'
scripts/pcb_ai/render_board.sh kicad/candidates/trial-01/ellora.kicad_pcb
scripts/pcb_ai/run_drc.sh kicad/candidates/trial-01/ellora.kicad_pcb kicad/candidates/reports/candidate.json
scripts/pcb_ai/drc_compare.py kicad/candidates/reports/baseline.json kicad/candidates/reports/candidate.json
scripts/pcb_ai/routing_drc_summary.py kicad/candidates/reports/baseline.json kicad/candidates/reports/candidate.json
```

Routing requires a distinct output under `kicad/candidates/` with matching
project settings. An existing output must still be an identical copy of the
input. Source defaults are retained: F.Cu/B.Cu, escalation off, strict sizes,
no automatic DRC-setting changes, same-net pad clearance 0.2 mm. Review these
settings against Ellora's eventual stackup and design rules before routing.

`drc_compare.py` reports counts. `routing_drc_summary.py` also reports newly
introduced violation type/item-UUID identities. Inspect full reports when
geometry changes; identity and count comparisons are not geometric proofs.

## Placement and advanced tools

Use KiCad's bundled Python for native geometry:

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 scripts/pcb_ai/placement_geometry.py kicad/ellora.kicad_pcb kicad/candidates/reports/placement.json --allow-missing-outline
.venv-krt/bin/python scripts/pcb_ai/placement_review.py kicad/candidates/reports/placement.json --png kicad/candidates/reports/placement.png
```

`--allow-missing-outline` is for initial placement only. Missing-outline findings
remain explicit and edge-clearance checks are unavailable. Normal exports and
routing studies require a valid outline. Placement review uses native
courtyards/pad bounding boxes and conservative hole-access checks. Connector
cables, clip access, latch service clearance and permitted overhangs require
manufacturer-based review; H1 is not treated as a screw.

Additional ported helpers cover explicit placement/copper edits, copper
geometry export, ground connectivity, scoped grid routing, routing anchors,
track cleanup, route-style audits and silkscreen planning. Read each script's
docstring and arguments before use. Scripts importing `pcbnew` use KiCad's
Python; geometry/planning scripts use `.venv-krt/bin/python`. Take native DRC
baselines and use candidate copies for modifications.

Elbrewtor-specific coordinate recipes, thermal-slot modifications, sensor
fanout experiments, footprint repairs and fabrication decisions remain in the
source project. They describe a different board; the reusable tooling and
OpenCode setup are local here. Firmware/build instructions are based on
Ellora's actual status, not elbrewtor's hydrometer firmware.

## Installation verification

Verified on KiCad 10.0.6 / KRT v0.24.3:

- OpenCode discovers all five configured agents, seven PCB commands and the
  routing skill, with the copied model IDs available.
- Candidate creation preserves project files and all local library/model assets.
- Board inspection finds two footprints, zero tracks, vias or zones.
- Native DRC reproduces one `invalid_outline` finding and 25 unconnected items.
- KRT rendering, native placement/copper exports and placement rendering work.
  Placement review explicitly reports the missing outline.
- DRC self-comparison reports zero count deltas and zero added violations.
- Datasheet PDF-to-Markdown conversion passes a sample-document check; both
  Python environments pass `pip check`.

Smoke-test outputs live in ignored `kicad/candidates/setup-smoke/` and
`kicad/candidates/reports/`. Routing is checked through dependency loading and
wrapper preflight checks; actual route generation awaits a routable layout.
