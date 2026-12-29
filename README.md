# KiCad template for JLCPCB fabrication and assembly

A ready-to-use KiCad 9 / KiCad 10 project template for boards you plan to order from JLCPCB. It sets up the JLCPCB stackup, design rules and net classes for you, and one command turns your finished design into the files JLCPCB asks for: a Gerber and drill zip, a BOM with LCSC part numbers, and a CPL (pick-and-place) file.

![Example JLCPCB BOM and CPL output](images/example_bom_cpl.png)

*BOM and CPL files written by `scripts/export_jlcpcb.py` for a two-sided board. Long footprint names are shortened in this picture only.*

## What you get

- **Project template** (`template/`) with a 100 x 80 mm outline, four M3 mounting holes, an Engineering Services drawing sheet, and placeholder branding on the top and bottom silkscreen.
- **JLCPCB stackups** for 2 layers, 4 layers (JLC04161H-7628) and 6 layers (JLC06161H-7628), 1.6 mm, 1 oz. Switch with `scripts/set_stackup.py`.
- **Design rules** set slightly inside JLCPCB's published limits, plus custom rules in `.kicad_dru` for tracks, clearance, edge clearance, vias, holes and silkscreen text.
- **Net classes**: Default, Power, HighCurrent, USB_90R_4L and USB_90R_6L, with patterns that assign supply and USB nets automatically.
- **Export script** (`scripts/export_jlcpcb.py`) that runs ERC and DRC, writes the Gerber and drill zip, the JLCPCB BOM and CPL, a schematic PDF and an export log.
- **DFM checklist** ([docs/jlcpcb-dfm-checklist.md](docs/jlcpcb-dfm-checklist.md)) to go through before you order.
- **GitHub Actions workflow** that builds the production package on every push.

## Quick start

You need KiCad 9 or KiCad 10 (`kicad-cli` on your PATH) and Python 3.

```bash
# 1. Create a new project from the template (2, 4 or 6 layers)
python3 scripts/new_project.py my_sensor_board --layers 4 --out ~/projects

# 2. Design in KiCad. Add an "LCSC" field to each part for the JLCPCB BOM.

# 3. Build the JLCPCB package
python3 scripts/export_jlcpcb.py ~/projects/my_sensor_board
```

You can also copy the `template/` folder by hand and rename the files.

The package is written to `my_sensor_board/production/my_sensor_board-<rev>/`:

| File | Contents |
|---|---|
| `my_sensor_board-<rev>_gerbers.zip` | Gerbers with Protel extensions, plus PTH and NPTH Excellon drill files |
| `my_sensor_board-<rev>_BOM_JLCPCB.csv` | `Comment, Designator, Footprint, LCSC Part #` |
| `my_sensor_board-<rev>_CPL_JLCPCB.csv` | `Designator, Mid X, Mid Y, Layer, Rotation` |
| `my_sensor_board-<rev>_schematic.pdf` | Schematic PDF for review |
| `my_sensor_board-<rev>_ERC.rpt`, `_DRC.rpt` | ERC report, and DRC report including schematic parity |
| `my_sensor_board-<rev>_export_log.txt` | Summary: layer count, files, DNP parts left out, parts with no LCSC number, ERC/DRC counts |

### BOM and CPL notes

- The LCSC number is read from a symbol field named `LCSC` (also accepted: `LCSC Part #`, `LCSC_PN`, `JLCPCB Part #`). If the symbol has none, the footprint field on the board is used.
- Parts marked DNP are left out of the BOM and CPL. Use `--keep-dnp-in-bom` to list them in the BOM marked `(DNP)`.
- Mounting holes, fiducials, logos and test points are left out, as are footprints excluded from the BOM or position files.
- Always check the CPL in the JLCPCB assembly preview. Some footprints use a different zero rotation from JLCPCB's library and need a correction.

## Changing the layer count later

```bash
python3 scripts/set_stackup.py my_sensor_board/my_sensor_board.kicad_pcb --layers 6
```

See [docs/stackups-and-rules.md](docs/stackups-and-rules.md) for the stackups, net classes and rule values.

## Silkscreen branding

The template board carries the Engineering Services logo, "Rizwan Isa" and "Engineering Services" in the middle of both the top and bottom silkscreen, clear of the mounting holes. They are placeholders: move them to open space on your own board, or delete them.

## Example production package

![ESP32-S3 4-layer board, populated 3D view](images/example_esp32s3_board.jpg)

![JLCPCB production and DFM package summary for the ESP32-S3 board](images/example_dfm_package.webp)

*Example from the Engineering Services portfolio: an ESP32-S3 4-layer board with its JLCPCB production package. See [NOTICE.md](NOTICE.md) for credits.*

## Checked with

- KiCad 9.0.2 and KiCad 10.0.9 command-line tools.
- Template ERC and DRC: 0 errors, 0 warnings, 0 unconnected pads, 0 schematic parity issues, on both versions.
- New projects created with 2, 4 and 6 layers, and Gerber zips checked for the right copper layers.
- Export tested on populated boards with parts on both sides, LCSC fields and DNP parts.

## GitHub Actions

`.github/workflows/jlcpcb-outputs.yml` runs the export in the KiCad 9 container and uploads the production package as a build artifact.

## Licence

MIT. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).

---

**Need a custom board or firmware? Engineering Services — [rizwan-isa.github.io](https://rizwan-isa.github.io)**

Schematic capture, multilayer KiCad PCB layout, JLCPCB DFM review and turnkey BOM/CPL packages, and embedded firmware for ESP32, STM32 and RP2040.
