#!/usr/bin/env python3
"""Switch a KiCad board between the JLCPCB 2-, 4- and 6-layer stackups.

Usage:
    python3 scripts/set_stackup.py path/to/board.kicad_pcb --layers 4
    python3 scripts/set_stackup.py path/to/board.kicad_pcb --layers 6 --dry-run

The stackups follow JLCPCB's published 1.6 mm, 1 oz builds:
    2 layers : 1.6 mm FR-4 core
    4 layers : JLC04161H-7628
    6 layers : JLC06161H-7628
Check the current JLCPCB impedance calculator before ordering controlled-impedance boards;
JLCPCB may substitute materials.

Works on the .kicad_pcb file directly, so it runs with KiCad 9 or KiCad 10 installed
(no pcbnew Python module needed). Inner-layer copper on layers that disappear is
reported and the change is refused unless --force is given.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CU_IDS = {"F.Cu": 0, "B.Cu": 2, "In1.Cu": 4, "In2.Cu": 6, "In3.Cu": 8, "In4.Cu": 10}

STACKUPS = {
    2: {
        "name": "JLCPCB 2-layer 1.6 mm, 1 oz",
        "copper": ["F.Cu", "B.Cu"],
        "items": [
            ("F.Cu", "copper", 0.035, None),
            ("dielectric 1", "core", 1.51, "FR4"),
            ("B.Cu", "copper", 0.035, None),
        ],
    },
    4: {
        "name": "JLC04161H-7628 (4-layer, 1.6 mm, 1 oz)",
        "copper": ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"],
        "items": [
            ("F.Cu", "copper", 0.035, None),
            ("dielectric 1", "prepreg", 0.2104, "7628"),
            ("In1.Cu", "copper", 0.0152, None),
            ("dielectric 2", "core", 1.065, "FR4 core"),
            ("In2.Cu", "copper", 0.0152, None),
            ("dielectric 3", "prepreg", 0.2104, "7628"),
            ("B.Cu", "copper", 0.035, None),
        ],
    },
    6: {
        "name": "JLC06161H-7628 (6-layer, 1.6 mm, 1 oz)",
        "copper": ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"],
        "items": [
            ("F.Cu", "copper", 0.035, None),
            ("dielectric 1", "prepreg", 0.2104, "7628"),
            ("In1.Cu", "copper", 0.0152, None),
            ("dielectric 2", "core", 0.4, "FR4 core"),
            ("In2.Cu", "copper", 0.0152, None),
            ("dielectric 3", "prepreg", 0.2028, "7628"),
            ("In3.Cu", "copper", 0.0152, None),
            ("dielectric 4", "core", 0.4, "FR4 core"),
            ("In4.Cu", "copper", 0.0152, None),
            ("dielectric 5", "prepreg", 0.2104, "7628"),
            ("B.Cu", "copper", 0.035, None),
        ],
    },
}


def find_block(text: str, key: str, start: int = 0) -> tuple[int, int] | None:
    """Return (start, end) of the s-expression that begins with '(key' at or after start."""
    m = re.compile(r"\(" + re.escape(key) + r"(?=[\s)])").search(text, start)
    if not m:
        return None
    depth, i, in_str = 0, m.start(), False
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return m.start(), i + 1
        i += 1
    raise ValueError(f"unbalanced s-expression for {key}")


def stackup_text(layers: int, mask_color: str, finish: str) -> str:
    su = STACKUPS[layers]
    out = ["(stackup"]
    out += ['\t\t\t(layer "F.SilkS"', '\t\t\t\t(type "Top Silk Screen")', '\t\t\t\t(color "White")', "\t\t\t)"]
    out += ['\t\t\t(layer "F.Paste"', '\t\t\t\t(type "Top Solder Paste")', "\t\t\t)"]
    out += ['\t\t\t(layer "F.Mask"', '\t\t\t\t(type "Top Solder Mask")', f'\t\t\t\t(color "{mask_color}")',
            "\t\t\t\t(thickness 0.01)", "\t\t\t)"]
    for name, kind, thk, mat in su["items"]:
        out.append(f'\t\t\t(layer "{name}"')
        out.append(f'\t\t\t\t(type "{kind}")')
        if kind != "copper":
            out.append('\t\t\t\t(color "FR4 natural")')
        out.append(f"\t\t\t\t(thickness {thk})")
        if mat:
            out.append(f'\t\t\t\t(material "{mat}")')
            out.append(f"\t\t\t\t(epsilon_r {4.5 if layers == 2 else 4.4})")
            out.append("\t\t\t\t(loss_tangent 0.02)")
        out.append("\t\t\t)")
    out += ['\t\t\t(layer "B.Mask"', '\t\t\t\t(type "Bottom Solder Mask")', f'\t\t\t\t(color "{mask_color}")',
            "\t\t\t\t(thickness 0.01)", "\t\t\t)"]
    out += ['\t\t\t(layer "B.Paste"', '\t\t\t\t(type "Bottom Solder Paste")', "\t\t\t)"]
    out += ['\t\t\t(layer "B.SilkS"', '\t\t\t\t(type "Bottom Silk Screen")', '\t\t\t\t(color "White")', "\t\t\t)"]
    out += [f'\t\t\t(copper_finish "{finish}")', "\t\t\t(dielectric_constraints no)", "\t\t)"]
    return "\n".join(out)


def layers_text(layers: int, old_block: str) -> str:
    """Rebuild the (layers ...) table, keeping non-copper layers from the old table."""
    copper = STACKUPS[layers]["copper"]
    inner_type = {c: ("signal" if c in ("F.Cu", "B.Cu") else "signal") for c in copper}
    lines = ["(layers"]
    for c in copper:
        if c == "B.Cu":
            continue
        lines.append(f'\t\t({CU_IDS[c]} "{c}" {inner_type[c]})')
    lines.append(f'\t\t({CU_IDS["B.Cu"]} "B.Cu" signal)')
    for ln in old_block.splitlines()[1:]:
        m = re.match(r'\s*\((\d+) "([^"]+)"', ln)
        if m and m.group(2).endswith(".Cu"):
            continue
        if ln.strip() == ")":
            continue
        lines.append(ln.rstrip())
    lines.append("\t)")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", type=Path)
    ap.add_argument("--layers", type=int, choices=(2, 4, 6), required=True)
    ap.add_argument("--mask-color", default="Green")
    ap.add_argument("--finish", default="LeadFree HASL", help='e.g. "LeadFree HASL", "ENIG"')
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="allow removing inner layers that still carry copper")
    a = ap.parse_args()

    text = a.board.read_text(encoding="utf-8")
    lb = find_block(text, "layers")
    if not lb:
        print("error: no (layers ...) table found", file=sys.stderr)
        return 2
    old_layers = text[lb[0]:lb[1]]
    present = [n for n in re.findall(r'"((?:F|B|In\d+)\.Cu)"', old_layers)]
    target = STACKUPS[a.layers]["copper"]
    removed = [c for c in present if c not in target]
    # Count references to a removed layer outside the layer table and the stackup definition.
    body = text[:lb[0]] + text[lb[1]:]
    setup = find_block(body, "setup")
    if setup:
        sb = find_block(body, "stackup", setup[0])
        if sb and sb[0] < setup[1]:
            body = body[:sb[0]] + body[sb[1]:]
    used = []
    for c in removed:
        n = len(re.findall(r'"' + re.escape(c) + r'"', body))
        if n > 0:
            used.append((c, n))
    if used and not a.force:
        print("refusing: these inner layers would be removed but still carry items: "
              + ", ".join(f"{c} ({n} refs)" for c, n in used) + ". Use --force to continue.", file=sys.stderr)
        return 3

    new_layers = layers_text(a.layers, old_layers)
    text2 = text[:lb[0]] + new_layers + text[lb[1]:]

    setup = find_block(text2, "setup")
    if not setup:
        print("error: no (setup ...) block", file=sys.stderr)
        return 2
    sb = find_block(text2, "stackup", setup[0])
    su = stackup_text(a.layers, a.mask_color, a.finish)
    if sb and sb[0] < setup[1]:
        text2 = text2[:sb[0]] + su + text2[sb[1]:]
    else:
        insert_at = setup[0] + len("(setup")
        text2 = text2[:insert_at] + "\n\t\t" + su + text2[insert_at:]

    total = sum(t for _, _, t, _ in STACKUPS[a.layers]["items"]) + 0.02
    print(f"{a.board.name}: {len(present)} -> {a.layers} copper layers, {STACKUPS[a.layers]['name']}, "
          f"stack about {total:.2f} mm incl. mask")
    if a.dry_run:
        print(su)
        return 0
    a.board.write_text(text2, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
