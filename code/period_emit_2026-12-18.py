# -*- coding: utf-8 -*-
"""A-0221: emit the period rows from period_results_2026-12-18.json, which the compute script wrote."""
import csv, importlib.util, io, json, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
P = json.load(io.open(os.path.join(HERE, "period_results_2026-12-18.json"), encoding="utf-8"))
have = {r["location"].split(":", 1)[1] for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
        if ":" in r["location"]}
REG.set_deliverable(SUP)
n = skip = 0
for e in P["emit"]:
    loc = "period:%s" % e["slug"]
    if loc in have: skip += 1; continue
    REG.emit(e["value"], loc, source_file=P["source_file"], selector=e["selector"],
             transform=e["transform"], source_recipe=P["recipe"]); n += 1
print("emitted %d, already present %d, of %d computed" % (n, skip, len(P["emit"])))
rows = list(csv.DictReader(io.open(REGCSV, encoding="utf-8")))
pr = [r for r in rows if r["location"].split(":", 1)[-1].startswith("period:")]
print("period rows now in the register: %d; register total %d" % (len(pr), len(rows)))
