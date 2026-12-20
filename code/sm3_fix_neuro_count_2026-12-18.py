# -*- coding: utf-8 -*-
"""Fix: the neuro files cover 24 journals across 9 files; the sentence said 9 for both."""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
NEU = os.path.expanduser("~/mnt/startup/manuscript-corpus/journal_audit/neuro")
POL = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "journal_policy", "policies.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
js = set()
for f in sorted(os.listdir(NEU)):
    if f.startswith("policies_g") and f.endswith(".csv"):
        js |= {r["journal"] for r in csv.DictReader(
               io.open(os.path.join(NEU, f), encoding="utf-8", errors="replace"))}
print("   neuroscience policy files cover %d journals" % len(js))
if len(js) != 24:
    raise SystemExit("REFUSED: expected 24 neuroscience journals, counted %d" % len(js))
have = {r["location"].split(":", 1)[1] for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
        if ":" in r["location"]}
REG.set_deliverable(SUP)
if "sm3:journals_neuro" not in have:
    REG.emit(len(js), "sm3:journals_neuro", source_file=POL,
             selector="journals covered by the journal_audit/neuro policy files",
             transform="integer",
             source_recipe="the nine journal_audit/neuro/policies_g*.csv files, journals counted "
                           "directly.")
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
n = reg.get("sm3:journals_neuro", "24")
txt = io.open(SUP, encoding="utf-8").read()
OLD = "`policies.csv` holds 23 of them; the other 9, all neuroscience titles, are coded across"
NEW = ("`policies.csv` holds 23 of them; the other %s, all neuroscience titles, are coded across" % n)
if OLD not in txt:
    raise SystemExit("REFUSED: the sentence to fix is not present as written")
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(txt.replace(OLD, NEW))
print("fixed: 'the other %s, all neuroscience titles'" % n)
