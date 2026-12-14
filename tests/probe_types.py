# -*- coding: utf-8 -*-
"""Зонды типов стельки (diabetic/child/sport): web vs CLI (паритет insoleType)."""
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
import stl_volume as sv  # noqa: E402

OUT = os.path.join(TESTS, "out")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.makedirs(OUT, exist_ok=True)
    probes = json.load(open(os.path.join(TESTS, "fixtures", "probes_types.json"), encoding="utf-8"))
    if isinstance(probes, str):
        probes = json.loads(probes)
    for p in probes:
        path = os.path.join(OUT, p["name"] + ".json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(p["json"])
        m = sv.measure_design(path)
        rel = abs(m["volume"] - p["webVolR"]) / p["webVolR"]
        print(f"{p['name']}: web={p['webVolR']} cli={m['volume']} rel={rel:.4f}")


if __name__ == "__main__":
    main()
