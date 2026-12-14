# -*- coding: utf-8 -*-
"""Объём/bbox бинарного STL (stdlib only) + золотые тесты геометрии.

Использование:
  python tests/stl_volume.py <file.stl>              — напечатать объём/bbox
  python tests/stl_volume.py --record                — записать эталоны (CLI-оракул)
  python tests/stl_volume.py                         — проверить эталоны

Оракул — InsoleForge.Cli.exe export-stl: он определяет печатную геометрию.
"""
import json
import math
import os
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "InsoleForge.Cli.exe")
EXAMPLES = os.path.join(ROOT, "Примеры_стелек")
GOLDENS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "goldens.json")


def read_stl(path):
    """Бинарный STL -> список треугольников [(p1,p2,p3)], p=(x,y,z).

    Бинарность определяется надёжно: у валидного бинарного STL длина равна
    84 + 50*n (заголовки многих экспортёров начинаются с 'solid facet...').
    """
    with open(path, "rb") as f:
        data = f.read()
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + 50 * n:
            tris = []
            off = 84
            for _ in range(n):
                vals = struct.unpack_from("<12fH", data, off)
                off += 50
                p = [tuple(vals[3 + 3 * i:6 + 3 * i]) for i in range(3)]
                tris.append(tuple(p))
            return tris
    raise ValueError("не бинарный STL (или файл повреждён): %s" % path)


def volume(tris):
    """Объём замкнутого меша (дивергентная теорема), мм³."""
    v = 0.0
    for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in tris:
        v += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return abs(v) / 6.0


def bbox(tris):
    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def cli_stl(design_path, out_path):
    r = subprocess.run([CLI, "export-stl", design_path, out_path],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=ROOT)
    if r.returncode != 0:
        raise RuntimeError(f"CLI export-stl failed: {r.stdout} {r.stderr}")
    return out_path


def measure_design(design_path):
    with tempfile.TemporaryDirectory() as td:
        stl = cli_stl(design_path, os.path.join(td, "o.stl"))
        tris = read_stl(stl)
        lo, hi = bbox(tris)
    return {
        "volume": round(volume(tris), 1),
        "tris": len(tris),
        "bbox": [list(lo), list(hi)],
    }


def canonical_names():
    return sorted(f[:-5] for f in os.listdir(EXAMPLES) if f.endswith(".json"))


def main():
    # кириллические имена на консолях с non-UTF8 кодировкой (Windows runners)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--record" in sys.argv:
        goldens = {}
        for name in canonical_names():
            m = measure_design(os.path.join(EXAMPLES, name + ".json"))
            goldens[name] = m
            print(f"recorded {name}: vol={m['volume']} tris={m['tris']}")
        with open(GOLDENS, "w", encoding="utf-8") as f:
            json.dump(goldens, f, ensure_ascii=False, indent=2)
        print(f"OK goldens -> {GOLDENS}")
        return
    with open(GOLDENS, encoding="utf-8") as f:
        goldens = json.load(f)
    failures = 0
    for name, g in goldens.items():
        m = measure_design(os.path.join(EXAMPLES, name + ".json"))
        rel = abs(m["volume"] - g["volume"]) / max(g["volume"], 1e-9)
        ok = rel <= 0.02 and m["tris"] == g["tris"]
        status = "OK " if ok else "FAIL"
        print(f"{status} {name}: vol={m['volume']} (golden {g['volume']}, rel {rel:.4f}) tris={m['tris']}=={g['tris']}")
        failures += 0 if ok else 1
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
