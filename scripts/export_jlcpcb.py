#!/usr/bin/env python3
"""Generate a JLCPCB fabrication and assembly package from a KiCad 9/10 project.

Outputs (in <project>/production/<project>-<rev>/ by default):
    gerber/<project>-<rev>_gerbers.zip   Gerbers (Protel extensions) + Excellon drill files
    <project>-<rev>_BOM_JLCPCB.csv      Comment, Designator, Footprint, LCSC Part #
    <project>-<rev>_CPL_JLCPCB.csv      Designator, Mid X, Mid Y, Layer, Rotation
    <project>-<rev>_schematic.pdf       Schematic PDF
    <project>-<rev>_ERC.rpt / _DRC.rpt  ERC and DRC reports (DRC includes schematic parity)
    <project>-<rev>_export_log.txt      Summary, including parts with no LCSC number

Usage:
    python3 scripts/export_jlcpcb.py path/to/project.kicad_pro
    python3 scripts/export_jlcpcb.py path/to/project_dir --rev B --out /tmp/fab

Only kicad-cli and Python 3 are needed. Nothing is uploaded anywhere.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

LCSC_FIELDS = ["LCSC", "LCSC Part #", "LCSC Part", "LCSC_PN", "LCSC PN", "JLCPCB Part #"]
SKIP_REF = re.compile(r"^(H\d+|MH\d+|FID\d*|LOGO.*|ESLOGO.*|G\d+|REF\*\*|TP\d+)$", re.I)


def run(cmd: list[str], log: list[str]) -> subprocess.CompletedProcess:
    log.append("$ " + " ".join(cmd))
    cp = subprocess.run(cmd, capture_output=True, text=True)
    if cp.stdout.strip():
        log.append(cp.stdout.strip())
    if cp.stderr.strip():
        log.append(cp.stderr.strip())
    return cp


def find_project(p: Path) -> tuple[Path, Path, Path]:
    if p.is_dir():
        pros = sorted(p.glob("*.kicad_pro"))
        if not pros:
            sys.exit(f"no .kicad_pro in {p}")
        pro = pros[0]
    else:
        pro = p
    pcb = pro.with_suffix(".kicad_pcb")
    sch = pro.with_suffix(".kicad_sch")
    for f in (pro, pcb, sch):
        if not f.exists():
            sys.exit(f"missing {f}")
    return pro, pcb, sch


def copper_layers(pcb: Path) -> list[str]:
    text = pcb.read_text(encoding="utf-8")
    m = re.search(r"\n\t\(layers\n(.*?)\n\t\)", text, re.S)
    names = re.findall(r'"((?:F|B|In\d+)\.Cu)"', m.group(1) if m else "")
    inner = sorted([n for n in names if n.startswith("In")], key=lambda s: int(s[2:-3]))
    return ["F.Cu"] + inner + ["B.Cu"]


def read_revision(sch: Path) -> str:
    text = sch.read_text(encoding="utf-8")
    m = re.search(r'\(title_block.*?\(rev "([^"]*)"\)', text, re.S)
    rev = (m.group(1) if m else "").strip()
    return re.sub(r"[^A-Za-z0-9._-]+", "", rev) or "A"


def board_fields(pcb: Path) -> dict[str, dict[str, str]]:
    """Reference -> {field: value, '_dnp': .., '_bom': .., '_pos': ..} from the board."""
    text = pcb.read_text(encoding="utf-8")
    out: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"\n\t\(footprint ", text):
        start = m.start() + 1
        depth, i, ins = 0, start, False
        while i < len(text):
            c = text[i]
            if ins:
                if c == "\\":
                    i += 1
                elif c == '"':
                    ins = False
            elif c == '"':
                ins = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        blk = text[start:i + 1]
        ref = re.search(r'\(property "Reference" "([^"]*)"', blk)
        if not ref:
            continue
        d: dict[str, str] = {}
        for pm in re.finditer(r'\(property "([^"]+)" "((?:[^"\\]|\\.)*)"', blk):
            d.setdefault(pm.group(1), pm.group(2))
        attr = re.search(r"\(attr ([^)]*)\)", blk)
        a = attr.group(1) if attr else ""
        d["_dnp"] = "1" if re.search(r"\(dnp yes\)", blk) or "dnp" in a.split() else "0"
        d["_bom"] = "0" if "exclude_from_bom" in a else "1"
        d["_pos"] = "0" if "exclude_from_pos_files" in a else "1"
        out[ref.group(1)] = d
    return out


def lcsc_of(d: dict[str, str]) -> str:
    for f in LCSC_FIELDS:
        v = d.get(f, "").strip()
        if v:
            return v
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", type=Path)
    ap.add_argument("--rev", help="revision label used in file names (default: schematic title block rev)")
    ap.add_argument("--out", type=Path, help="output folder")
    ap.add_argument("--kicad-cli", default=shutil.which("kicad-cli") or "kicad-cli")
    ap.add_argument("--keep-dnp-in-bom", action="store_true", help="list DNP parts in the BOM (marked)")
    a = ap.parse_args()

    cli = a.kicad_cli
    pro, pcb, sch = find_project(a.project.resolve())
    name = pro.stem
    rev = a.rev or read_revision(sch)
    tag = f"{name}-{rev}"
    out = (a.out or (pro.parent / "production" / tag)).resolve()
    ger = out / "gerber"
    if out.exists():
        shutil.rmtree(out)
    ger.mkdir(parents=True)
    log: list[str] = [f"JLCPCB export for {name} rev {rev}", f"kicad-cli: {cli}",
                      dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
    problems = 0

    ver = run([cli, "--version"], log).stdout.strip()
    log.append(f"KiCad version: {ver}")

    # ERC / DRC
    erc = out / f"{tag}_ERC.rpt"
    drc = out / f"{tag}_DRC.rpt"
    run([cli, "sch", "erc", "--severity-all", "-o", str(erc), str(sch)], log)
    run([cli, "pcb", "drc", "--severity-all", "--schematic-parity", "-o", str(drc), str(pcb)], log)

    # Gerbers
    cu = copper_layers(pcb)
    layers = ",".join(cu + ["F.Paste", "B.Paste", "F.SilkS", "B.SilkS", "F.Mask", "B.Mask", "Edge.Cuts"])
    run([cli, "pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask", "--no-x2",
         "--use-drill-file-origin", "-o", str(ger) + "/", str(pcb)], log)
    run([cli, "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-units", "mm",
         "--excellon-zeros-format", "decimal", "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
         "-o", str(ger) + "/", str(pcb)], log)

    zip_path = out / f"{tag}_gerbers.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ger.iterdir()):
            if f.suffix.lower() in (".pdf",) or f.name.endswith("-drl_map.pdf"):
                continue
            z.write(f, f.name)
    gerber_files = sorted(n for n in zipfile.ZipFile(zip_path).namelist())

    # Schematic PDF
    run([cli, "sch", "export", "pdf", "-o", str(out / f"{tag}_schematic.pdf"), str(sch)], log)

    # BOM from schematic, LCSC from symbol fields (fallback: board fields)
    raw_bom = out / "_bom_raw.csv"
    fields = ["Reference", "Value", "Footprint", "${DNP}"] + ["${QUANTITY}"]
    run([cli, "sch", "export", "bom", "--fields", ",".join(fields),
         "--labels", "Reference,Value,Footprint,DNP,Qty", "--ref-range-delimiter", "",
         "-o", str(raw_bom), str(sch)], log)
    bf = board_fields(pcb)

    # symbol-level fields: export one row per symbol with all user fields is not available in kicad-cli,
    # so read LCSC fields from the schematic text directly.
    sch_fields: dict[str, dict[str, str]] = {}
    for sf in sorted(sch.parent.glob("*.kicad_sch")):
        t = sf.read_text(encoding="utf-8")
        for m in re.finditer(r"\n\t\(symbol\n", t):
            start = m.start() + 1
            depth, i, ins = 0, start, False
            while i < len(t):
                c = t[i]
                if ins:
                    if c == "\\":
                        i += 1
                    elif c == '"':
                        ins = False
                elif c == '"':
                    ins = True
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            blk = t[start:i + 1]
            if "(lib_id" not in blk:
                continue
            props = {pm.group(1): pm.group(2) for pm in re.finditer(r'\(property "([^"]+)" "((?:[^"\\]|\\.)*)"', blk)}
            ref = props.get("Reference", "")
            if ref:
                props["_in_bom"] = "0" if "(in_bom no)" in blk else "1"
                props["_dnp"] = "1" if "(dnp yes)" in blk else "0"
                sch_fields[ref] = props

    rows = list(csv.DictReader(raw_bom.open(encoding="utf-8-sig")))
    raw_bom.unlink()
    groups: dict[tuple, list[str]] = {}
    missing: list[str] = []
    dnp_parts: list[str] = []
    for r in rows:
        ref = r["Reference"].strip()
        if not ref or ref.startswith("#") or SKIP_REF.match(ref):
            continue
        sp = sch_fields.get(ref, {})
        bp = bf.get(ref, {})
        if sp.get("_in_bom", "1") == "0" or bp.get("_bom", "1") == "0":
            continue
        dnp = r.get("DNP", "").strip() not in ("", "0") or sp.get("_dnp") == "1" or bp.get("_dnp") == "1"
        if dnp:
            dnp_parts.append(ref)
            if not a.keep_dnp_in_bom:
                continue
        lcsc = lcsc_of(sp) or lcsc_of(bp)
        if not lcsc:
            missing.append(ref)
        key = (r["Value"], r["Footprint"].split(":")[-1], lcsc, "DNP" if dnp else "")
        groups.setdefault(key, []).append(ref)

    def nat(s: str):
        return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]

    bom_path = out / f"{tag}_BOM_JLCPCB.csv"
    with bom_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (val, fp, lcsc, dnp), refs in sorted(groups.items(), key=lambda kv: nat(sorted(kv[1], key=nat)[0])):
            refs = sorted(refs, key=nat)
            comment = val + (" (DNP)" if dnp else "")
            w.writerow([comment, ",".join(refs), fp, lcsc])

    # CPL from position export
    raw_pos = out / "_pos_raw.csv"
    run([cli, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--exclude-dnp",
         "--use-drill-file-origin", "-o", str(raw_pos), str(pcb)], log)
    cpl_path = out / f"{tag}_CPL_JLCPCB.csv"
    n_cpl = 0
    with raw_pos.open(encoding="utf-8-sig") as fi, cpl_path.open("w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in csv.DictReader(fi):
            ref = r["Ref"].strip()
            bp = bf.get(ref, {})
            if SKIP_REF.match(ref) or bp.get("_pos", "1") == "0" or bp.get("_bom", "1") == "0":
                continue
            side = "Top" if r["Side"].lower().startswith("top") else "Bottom"
            rot = float(r["Rot"]) % 360.0
            w.writerow([ref, f'{float(r["PosX"]):.4f}mm', f'{float(r["PosY"]):.4f}mm', side, f"{rot:.4f}"])
            n_cpl += 1
    raw_pos.unlink()

    def count(rpt: Path, pat: str) -> str:
        if not rpt.exists():
            return "n/a"
        m = re.search(pat, rpt.read_text(encoding="utf-8", errors="replace"))
        return m.group(1) if m else "see report"

    erc_count = count(erc, r'ERC messages: (\d+)')
    drc_count = count(drc, r'Found (\d+) DRC violations')
    unconnected_count = count(drc, r'Found (\d+) unconnected pads')
    footprint_count = count(drc, r'Found (\d+) Footprint errors')

    summary = [
        "",
        "Summary",
        f"  Copper layers: {len(cu)} ({', '.join(cu)})",
        f"  Gerber zip: {zip_path.name} ({len(gerber_files)} files)",
        "    " + ", ".join(gerber_files),
        f"  BOM lines: {len(groups)}  -> {bom_path.name}",
        f"  CPL placements: {n_cpl}  -> {cpl_path.name}",
        f"  DNP parts {'kept' if a.keep_dnp_in_bom else 'left out'}: {', '.join(sorted(dnp_parts, key=nat)) or 'none'}",
        f"  Parts without an LCSC number: {', '.join(sorted(missing, key=nat)) or 'none'}",
        f"  ERC messages: {erc_count}",
        f"  DRC violations: {drc_count}; unconnected pads: {unconnected_count}; footprint/parity issues: {footprint_count}",
        "",
        "Before ordering: open the Gerber zip in the JLCPCB viewer, and check every CPL rotation and side in the JLCPCB assembly preview.",
    ]
    if missing:
        problems += 0
    (out / f"{tag}_export_log.txt").write_text("\n".join(log + summary) + "\n", encoding="utf-8")
    print("\n".join(summary[1:]))
    print(f"\nOutput folder: {out}")
    return problems


if __name__ == "__main__":
    sys.exit(main())
