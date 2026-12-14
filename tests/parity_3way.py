# -*- coding: utf-8 -*-
"""Трёхстороннее сравнение геометрии: web (JS) vs CLI vs FreeCAD на одном design.json."""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
import stl_volume as sv  # noqa: E402

ROOT = sv.ROOT
WORK = os.path.join(os.environ["TEMP"], "opencode", "stability-audit")
OUT = os.path.join(WORK, "out")
FC = r"C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe"


def freecad_volume(design_path):
    """Кладём design.json в корень (путь зашит в stelka_gen.py: DOC_DIR/../design.json)."""
    import shutil
    shutil.copy(design_path, os.path.join(ROOT, "design.json"))
    r = subprocess.run([FC, os.path.join(ROOT, "freecad", "stelka_gen.py")],
                       capture_output=True, text=True, cwd=ROOT, timeout=300)
    stl = os.path.join(ROOT, "freecad", "stelka.stl")
    if not os.path.exists(stl):
        raise RuntimeError(f"FreeCAD не создал STL: {r.stdout[-800:]} {r.stderr[-800:]}")
    tris = sv.read_stl(stl)
    return sv.volume(tris), len(tris)


def main():
    os.makedirs(OUT, exist_ok=True)
    designs = json.load(open(os.path.join(WORK, "designs.json"), encoding="utf-8"))
    rows = []
    for d in designs:
        p = os.path.join(OUT, d["name"] + ".json")
        with open(p, "w", encoding="utf-8") as f:
            f.write(d["json"])
        v = subprocess.run([sv.CLI, "validate", p], capture_output=True, text=True, cwd=ROOT)
        m = sv.measure_design(p)
        web = d["webVolR"]
        rel_cli = abs(m["volume"] - web) / web
        row = {
            "name": d["name"], "validate": (v.stdout + v.stderr).strip(),
            "cli_vol": m["volume"], "web_vol": web, "rel_cli_vs_web": round(rel_cli, 4),
            "cli_tris": m["tris"],
        }
        try:
            fvol, ftris = freecad_volume(p)
            row["fc_vol"] = round(fvol, 1)
            row["fc_tris"] = ftris
            row["rel_fc_vs_cli"] = round(abs(fvol - m["volume"]) / m["volume"], 4)
            row["rel_fc_vs_web"] = round(abs(fvol - web) / web, 4)
        except Exception as e:
            row["fc_error"] = str(e)[:300]
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False))
    with open(os.path.join(WORK, "parity.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
