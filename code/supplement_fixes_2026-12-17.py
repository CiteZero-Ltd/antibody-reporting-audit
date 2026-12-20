# -*- coding: utf-8 -*-
"""A-0211 item 2 / A-0209 item 6: register rows for every S-M1 count, S11's sources line, S6's 15 rows."""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
FRAME = os.path.join(ROOT, "10_antibody_reporting_audit", "reports", "session_reports",
                     "frame-queries-all-arms-2026-09-25.md")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/sup_fixes_values_2026-12-17.txt")
t = io.open(FRAME, encoding="utf-8", errors="replace").read()
P = {
 "neuro_removed_by_type": r"dataset \(([\d,]+)\)",
 "neuro_meeting_abstract_supplements": r"meeting-abstract supplement\s*\n?\s*\((\d+)\)",
 "neuro_addendum_titles": r"addendum or correction notice \((\d+)\)",
 "immunology_pmcids_ever_drawn": r"all\s+(\d+) PMCIDs ever drawn",
 "neuro_draw": r"Draw: ([\d,]+), seed 20260927",
 "neuro_extension": r"extension block of (\d+)",
}
vals = {}
for k, pat in P.items():
    m = re.search(pat, t, re.S)
    if m: vals[k] = int(m.group(1).replace(",", ""))
io.open(WORK, "w", encoding="utf-8").write("parsed %s\n" % vals)
print("working values: %s" % WORK)
missing = [k for k in P if k not in vals]
if missing:
    raise SystemExit("REFUSED: could not parse %s from the frame file; nothing emitted and the "
                     "supplement is untouched; values in %s" % (missing, WORK))
print("   parsed: %s" % vals)
R = {r["location"].split(":", 1)[1]: r["number_as_printed"]
     for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                                     encoding="utf-8")) if ":" in r["location"]}
REG.set_deliverable(SUP)
recipe = ("frame-queries-all-arms-2026-09-25.md, the record of the three searches as they were run. "
          "Each count is parsed from that file rather than transcribed.")
n = 0
SEL = {"neuro_removed_by_type": "neuroscience frame records removed by publication type at the per-record check",
       "neuro_meeting_abstract_supplements": "neuroscience frame records sitting in a meeting-abstract supplement",
       "neuro_addendum_titles": "neuroscience frame records whose title is an addendum or correction notice",
       "immunology_pmcids_ever_drawn": "PMCIDs ever drawn into the immunology arm, all confirmed in the open-access bucket",
       "neuro_draw": "papers drawn in the neuroscience arm's final draw, seed 20260927",
       "neuro_extension": "papers in the neuroscience extension block, seed 20260928"}
for k, v in vals.items():
    if "s_m1:%s" % k not in R:
        REG.emit(v, "s_m1:%s" % k, source_file=FRAME, selector=SEL[k], transform="integer",
                 source_recipe=recipe); n += 1
print("emitted %d S-M1 count rows" % n)
R = {r["location"].split(":", 1)[1]: r["number_as_printed"]
     for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                                     encoding="utf-8")) if ":" in r["location"]}
cur = io.open(SUP, encoding="utf-8").read()
# 1. S-M1: cite the counts that are now registered
OLD1 = ("removed 1,323 records by type, 30 in meeting-abstract "
        "supplements and 1 addendum title")
NEW1 = ("removed %s records by type (`s_m1:neuro_removed_by_type`), %s in meeting-abstract supplements "
        "(`s_m1:neuro_meeting_abstract_supplements`) and %s addendum title "
        "(`s_m1:neuro_addendum_titles`)"
        % (R["s_m1:neuro_removed_by_type"], R["s_m1:neuro_meeting_abstract_supplements"],
           R["s_m1:neuro_addendum_titles"]))
# 2. S11: sources line
OLD2 = "The class definitions are quoted from `classify.py`."
NEW2 = ("The class definitions are quoted from `classify.py`.\n\n"
        "Sources: `10_antibody_reporting_audit/output/reread_v2/full/final_reread_list.csv` and "
        "`v1_v2_per_paper.csv`; the class criterion from "
        "`reread_v2/precheck/scripts/classify.py`; the stratum composition from D-0079.")
# 3. S6: name all fifteen rows
OLD3 = ("Rows: `results8:<model>_or`, `_ci_low`, `_ci_high`; `s6:encouraged_<level>_level_share` and "
        "`_n`.")
MODELS = ["identification_paper_level", "identification_antibody_level", "validation_antibody_level",
          "obtainable", "machine_resolvable"]
allrows = ", ".join("`results8:%s_%s`" % (m, s) for m in MODELS for s in ("or", "ci_low", "ci_high"))
NEW3 = ("Rows, all fifteen: %s. Also `s6:encouraged_antibody_level_share`, "
        "`s6:encouraged_antibody_level_n`, `s6:encouraged_paper_level_share` and "
        "`s6:encouraged_paper_level_n`." % allrows)
fixes = [("S-M1 counts", OLD1, NEW1), ("S11 sources", OLD2, NEW2), ("S6 fifteen rows", OLD3, NEW3)]
for lab, old, new in fixes:
    if old not in cur:
        raise SystemExit("REFUSED: %s anchor not found; the supplement is untouched; values in %s"
                         % (lab, WORK))
    cur = cur.replace(old, new)
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur)
after = io.open(SUP, encoding="utf-8").read()
for lab, old, new in fixes:
    print("   %-18s applied = %s" % (lab, new[:40] in after))
print("supplement now %d bytes" % os.path.getsize(SUP))
