# Stackups, net classes and design rules

## Stackups

`scripts/set_stackup.py` writes one of these 1.6 mm, 1 oz stackups into the board.

| Layers | JLCPCB build | Build-up |
|---|---|---|
| 2 | 1.6 mm FR-4 | F.Cu 0.035 / core 1.51 / B.Cu 0.035 |
| 4 | JLC04161H-7628 | F.Cu 0.035 / 7628 prepreg 0.2104 / In1 0.0152 / core 1.065 / In2 0.0152 / 7628 prepreg 0.2104 / B.Cu 0.035 |
| 6 | JLC06161H-7628 | F.Cu 0.035 / 7628 prepreg 0.2104 / In1 0.0152 / core 0.4 / In2 0.0152 / 7628 prepreg 0.2028 / In3 0.0152 / core 0.4 / In4 0.0152 / 7628 prepreg 0.2104 / B.Cu 0.035 |

Thicknesses are in mm. JLCPCB may substitute laminate, so confirm the stackup in the impedance calculator for controlled-impedance work.

```bash
python3 scripts/set_stackup.py my_board/my_board.kicad_pcb --layers 6
```

The script refuses to remove an inner layer that still has tracks, vias, zones or footprints on it, unless you pass `--force`.

## Net classes

| Net class | Clearance | Track width | Via | Use |
|---|---|---|---|---|
| Default | 0.15 mm | 0.20 mm | 0.6 / 0.3 mm | Signals |
| Power | 0.20 mm | 0.50 mm | 0.8 / 0.4 mm | Supply rails. Nets starting with `+`, and nets containing `VBUS` or `VIN`, and `GND*` are assigned to it. |
| HighCurrent | 0.25 mm | 1.00 mm | 0.8 / 0.4 mm | Motor, battery and load paths. Assign by hand and size with IPC-2221 for your current and temperature rise. |
| USB_90R_4L | 0.15 mm | 0.20 mm | 0.6 / 0.3 mm | USB differential pairs on 4 layers. Pair width 0.20 mm, gap 0.15 mm as a starting point. |
| USB_90R_6L | 0.15 mm | 0.20 mm | 0.6 / 0.3 mm | USB differential pairs on 6 layers. Pair width 0.13 mm, gap 0.15 mm as a starting point. |

Nets containing `USB_D` are assigned to `USB_90R_4L`. Switch them to `USB_90R_6L` on a 6-layer board, and always confirm the pair geometry with the JLCPCB impedance calculator.

## Design rules

Board setup minimums and the custom rules in `template/es_jlcpcb_template.kicad_dru`:

| Rule | Template value | JLCPCB published limit |
|---|---|---|
| Minimum track width | 0.127 mm | 0.10 mm (1-2 layers), 0.09 mm (multilayer), 1 oz |
| Minimum clearance | 0.127 mm | 0.10 mm (1-2 layers), 0.09 mm (multilayer), 1 oz |
| Copper to routed edge | 0.30 mm | 0.20 mm |
| Via drill | 0.30 mm | 0.15 mm; 0.2 mm preferred minimum |
| Via diameter | 0.45 mm | 0.25 mm |
| Hole to hole | 0.25 mm | 0.20 mm via hole to via hole |
| Silkscreen text height | 0.80 mm | 1.0 mm recommended for legibility |
