# Ellora — ESP32-S3 / RAK5146 SPI + GPS carrier

## Project goal and status

Battery / USB-powered carrier for the RAK5146-215 EU868 SPI + GPS module,
controlled by ESP32-S3-WROOM-1U-N16R8. Read `README.md` and
`docs/HARDWARE.md` for the current design and requirements.

The A0 schematic is in KiCad 10. Initial PCB placement contains only the
locked J3 socket / H1 latch assembly, with no host-board outline or routing.
No firmware is included and no firmware stack has been selected.

## Project agents

`opencode.json` defines `build`, read-only `plan` and `research`, plus:

- `hw-fw-research`: component datasheets, ESP32-S3/RAK SDKs, power, interfaces,
  PCB design and bring-up.
- `scientist`: RF/link budgets, GPS timing, measurement physics, calibration,
  energy budgets and quantitative error analysis.

Primary agents can invoke these for focused research, or users can @-mention
them directly. Model selections live in the ignored `.opencode/opencode.json`;
the example alongside it documents the same structure. See
`docs/PCB_AI_ROUTING_SETUP.md` for setup.

## Reference workflow

- Discover reference material with `docs/**/*.md`; keep hardware facts in
  `docs/HARDWARE.md` and workflow instructions here.
- Search datasheet headings first, then relevant sections and exact tokens.
- Cite primary sources and distinguish verified facts from assumptions.
- Store datasheet Markdown in `docs/datasheets/`; source PDFs are ignored.
  Convert PDFs with `.venv/bin/python docs/datasheets/prepare_docs.py <pdf>`.
  Check the original manufacturer PDF for critical tables and figures.

## KiCad workflow

- Use the bundled `kicad-happy` skills in `.agents/skills/` for supplementary
  schematic, PCB and component reviews. For design changes, follow the
  project validation and candidate workflows below.
- Open `kicad/ellora.kicad_pro` and launch editors from Project Manager.
- Preserve schematic identifiers, local library/model paths, and authored work.
- J3/H1 and `RAK5146_SOCKET_AND_LATCH` are locked. Preserve their geometry and
  50.30 mm locating-hole row separation; see `docs/HARDWARE.md` before moving.
- **Do not rerun `scripts/build_project.py` after manual schematic edits.**
  It replaces generated files. Other initial-authoring scripts also require
  inspection before reuse.
- After schematic edits, export a fresh netlist to `validation/ellora.net`,
  run native ERC, then `python3 scripts/validate_project.py`. Update validation
  assertions only for reviewed, intentional connectivity changes.
- For PCB work, load the `pcb-routing` skill and use `scripts/pcb_ai/` and
  `/pcb/*` commands. Create a complete candidate project before editing.
- Use native KiCad DRC before and after candidate changes; compare individual
  findings as well as counts. Missing outline and unrouted connections are
  expected at the current initial-placement stage, not a completed-board pass.
- Review native courtyards, pads, mechanical envelopes and opposite-face
  access. H1 is a retention latch, not a generic mounting screw.
- Use KiCad's bundled Python for `pcbnew`; `.venv-krt` for KRT, Shapely and
  Pillow tools. These are separate Python runtimes.

## Project structure

- `kicad/ellora.kicad_{pro,sch,pcb}`: project, schematic and PCB.
- `kicad/my_symbols/`, `my_footprints.pretty/`, `my_3d_models/`: local assets.
- `docs/HARDWARE.md`, `components.csv`, `library-provenance.json`: references.
- `validation/`: existing schematic/connectivity/mechanical evidence.
- `scripts/`: initial-authoring and validation utilities.
- `scripts/pcb_ai/`: candidate-based PCB toolkit and dependency setup.
- `kicad/candidates/`: ignored candidate projects and review outputs.
