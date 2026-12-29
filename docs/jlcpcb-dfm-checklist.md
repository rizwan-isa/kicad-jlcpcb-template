# JLCPCB DFM and assembly checklist

Engineering Services. Use this before you upload a board to JLCPCB for fabrication and assembly.
Limits below come from JLCPCB's published capabilities page. Check the current page before ordering, because capabilities and prices change.

## Schematic

- [ ] ERC run with all severities. Every remaining error is fixed or explained in the release notes.
- [ ] Every part has the right footprint, and the footprint matches the package you will order.
- [ ] Every assembled part has an `LCSC` field with its LCSC part number (for example `C14663`).
- [ ] Parts you do not want assembled are marked DNP. The export script leaves DNP parts out of the BOM and CPL.
- [ ] USB-C sink ports have 5.1 kOhm on CC1 and CC2, unless the port is a source or dual-role port.
- [ ] Power input has reverse-polarity protection, or a note saying why it is not needed.
- [ ] Crystal load capacitors match the crystal's specified load capacitance.
- [ ] Decoupling capacitors are placed on the schematic next to the pins they serve, so placement is easy to check.

## Stackup and impedance

- [ ] Layer count and stackup chosen: 2-layer, JLC04161H-7628 (4-layer) or JLC06161H-7628 (6-layer). Use `scripts/set_stackup.py`.
- [ ] Inner layers assigned: on 4 layers, a typical choice is L2 = GND and L3 = power or signals.
- [ ] Controlled-impedance nets (USB, Ethernet, RF, MIPI, HDMI) use widths and gaps from the JLCPCB impedance calculator for the chosen stackup. The USB net classes in this template are starting values only.
- [ ] Impedance requirement written in the JLCPCB order remarks if you need controlled impedance.

## Layout and fabrication

- [ ] Board outline closed on Edge.Cuts, with no gaps or overlapping lines.
- [ ] Track width and spacing at least 0.127 mm (5 mil) for margin. JLCPCB minimum is 0.10 mm on 1 and 2 layers and 0.09 mm on multilayers, 1 oz copper.
- [ ] Copper to routed board edge at least 0.3 mm. The JLCPCB minimum is 0.2 mm; V-cut edges need 0.4 mm.
- [ ] Vias at least 0.3 mm drill and 0.45 mm diameter to avoid the extra charge for small vias.
- [ ] Via annular ring at least 0.075 mm. Plated through-hole pads have at least 0.15 mm annular ring on multilayer boards.
- [ ] Hole to hole spacing at least 0.25 mm.
- [ ] Via-in-pad called out as filled and capped, or kept out of pads.
- [ ] Thermal vias under exposed pads, with the paste openings split if the pad is large.
- [ ] Antenna keepout free of copper, traces and metal on every layer.
- [ ] Silkscreen does not sit on pads. Text height at least 0.8 to 1.0 mm and line thickness at least 0.15 mm.
- [ ] Polarity marks on diodes, LEDs, electrolytic capacitors and ICs, and pin 1 marked.
- [ ] Fiducials added if the assembly needs them, and mounting holes checked against the enclosure.

## Assembly

- [ ] Parts spaced so the pick-and-place machine and rework are practical. Check JLCPCB's minimum component spacing guidance.
- [ ] Through-hole parts: decide whether JLCPCB solders them or you fit them by hand.
- [ ] Bottom-side assembly: check whether it adds cost for your order.
- [ ] Extended parts checked for stock and for the loading fee.

## Outputs

- [ ] Run `python3 scripts/export_jlcpcb.py <project>.kicad_pro`.
- [ ] Gerber zip contains every copper layer, both masks, both pastes, both silkscreens, the outline and the drill files.
- [ ] Gerber zip opened in the JLCPCB Gerber viewer. Outline, drills and layers look right.
- [ ] BOM has Comment, Designator, Footprint and LCSC Part #, and the export log lists no parts without an LCSC number.
- [ ] CPL checked in the JLCPCB assembly preview: every part on the correct side, position and rotation. Some footprints need a rotation correction.
- [ ] DRC report saved with the release: 0 errors, 0 unconnected pads, or each remaining item explained.

## Sign-off

- [ ] ERC errors: 0, or each one explained.
- [ ] DRC errors: 0, or each one explained.
- [ ] Unconnected pads: 0.
- [ ] Revision and date updated on the schematic title block.
