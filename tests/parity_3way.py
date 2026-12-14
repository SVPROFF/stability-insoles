# -*- coding: utf-8 -*-
"""Трёхстороннее сравнение геометрии: web (JS) vs CLI vs FreeCAD на одном design.json.

Входы — tests/fixtures/designs.json (зафиксированные состояния конфигуратора).
FreeCAD опционален: путь к FreeCADCmd.exe — в переменной окружения FC_CMD
(локальная проверка; CI использует только CLI-оракул).
"""
import json
import os
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
import stl_volume as sv  # noqa: E402

ROOT = sv.ROOT
FIXTURES = os.path.join(TESTS, "fixtures")
FC = os.environ.get("FC_CMD", r"C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe")


def freecad_volume(design_path):
    """Кладём design.json в корень (stelka_gen.py ищет его рядом и в корне)."""
    import shutil
    shutil.copy(design_path, os.path.join(ROOT, "design.json"))
    r = subprocess.run([FC, os.path.join(ROOT, "freecad", "stelka_gen.py")],
                       capture_output=True, text=True, cwd=ROOT, timeout=600)
    stl = os.path.join(ROOT, "freecad", "stelka.stl")
    if not os.path.exists(stl):
        raise RuntimeError(f"FreeCAD не создал STL: {r.stdout[-800:]} {r.stderr[-800:]}")
    tris = sv.read_stl(stl)
    return sv.volume(tris), len(tris)


def main():
    os.makedirs(os.path.join(os.environ["TEMP"], "opencode", "stability-audit", "out"), exist_ok=True)
    designs = json.load(open(os.path.join(FIXTURES, "designs.json"), encoding="utf-8"))
    out_dir = os.path.join(FIXTURES, "..", "out")
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for d in designs:
        p = os.path.join(out_dir, d["name"] + ".json")
        with open(p, "w", encoding="utf-8") as f:
            f.write(d["json"])
        v = subprocess.run([sv.CLI, "validate", p], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=ROOT)
        m = sv.measure_design(p)
        web = d["webVolR"]
        row = {
            "name": d["name"], "validate": (v.stdout + v.stderr).strip(),
            "cli_vol": m["volume"], "web_vol": web, "rel_cli_vs_web": round(abs(m["volume"] - web) / web, 4),
            "cli_tris": m["tris"],
        }
        if os.environ.get("FC_CMD"):
            try:
                fvol, ftris = freecad_volume(p)
                row["fc_vol"] = round(fvol, 1)
                row["fc_tris"] = ftris
                row["rel_fc_vs_cli"] = round(abs(fvol - m["volume"]) / m["volume"], 4)
            except Exception as e:
                row["fc_error"] = str(e)[:300]
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
