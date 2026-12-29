#!/usr/bin/env python3
"""Create a new KiCad project from the Engineering Services JLCPCB template.

Usage:
    python3 scripts/new_project.py my_sensor_board --layers 4 --out ~/projects

Copies template/ to <out>/<name>/, renames the project files to <name>.*,
sets the stackup for 2, 4 or 6 layers, and fills the title.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "template"
OLD = "es_jlcpcb_template"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", help="new project name (letters, digits, _ and -)")
    ap.add_argument("--layers", type=int, choices=(2, 4, 6), default=4)
    ap.add_argument("--out", type=Path, default=Path.cwd(), help="parent folder for the new project")
    ap.add_argument("--title", help="schematic title (default: project name)")
    a = ap.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.name):
        sys.exit("project name may only contain letters, digits, _ and -")
    dest = (a.out / a.name).resolve()
    if dest.exists():
        sys.exit(f"{dest} already exists")
    shutil.copytree(TEMPLATE, dest, ignore=shutil.ignore_patterns("*-backups", "*.kicad_prl", "production", "fp-info-cache"))

    for f in sorted(dest.glob(f"{OLD}.*")):
        f.rename(f.with_name(a.name + f.suffix))
    for f in dest.rglob("*"):
        if f.is_file() and f.suffix in (".kicad_sch", ".kicad_pcb", ".kicad_pro", ".kicad_dru"):
            t = f.read_text(encoding="utf-8")
            t = t.replace(OLD, a.name)
            if f.suffix == ".kicad_sch":
                t = t.replace('(title "PROJECT NAME")', f'(title "{a.title or a.name}")', 1)
            f.write_text(t, encoding="utf-8")

    rc = subprocess.call([sys.executable, str(HERE / "set_stackup.py"), str(dest / f"{a.name}.kicad_pcb"),
                          "--layers", str(a.layers)])
    if rc:
        return rc
    print(f"Created {dest}")
    print(f"Open {dest / (a.name + '.kicad_pro')} in KiCad 9 or 10.")
    print("The branding on the top and bottom silkscreen is a placeholder: move or delete it to suit your board. Update the Rev A label when you change revision.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
