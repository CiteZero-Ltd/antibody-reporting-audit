# -*- coding: utf-8 -*-
"""A-0208 item 2: does the title's claim survive the robustness checks?

Reads the upper bounds from the register and the pooled figures from the SPSS extraction, emitting
the pooled rows that do not yet exist. Changes no printed figure.
"""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SPSS = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "reread_v2", "full",
                    "REREAD_SPSS_EXTRACTION_2026-12-07.md")
OUT = os.path.join(HERE, "results_title_check_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/title_check_values_2026-12-17.txt")
R = {r["location"].split(":", 1)[1]: r["number_as_printed"]
     for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                                     encoding="utf-8")) if ":" in r["location"]}
sp = {}
for l in io.open(SPSS, encoding="utf-8", errors="replace"):
    m = re.match(r"\|\s*(fully_reproducible_\w+)\s*\|\s*(\w+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|", l)
    if m: sp[(m.group(1), m.group(2))] = (float(m.group(3)), float(m.group(4)))
io.open(WORK, "w", encoding="utf-8").write("spss %s\n" % sp)
print("working values: %s" % WORK)
need = ["results2:fully_reproducible_balanced_ci_high",
        "sensitivity:fully_reproducible_september_balanced_supp_read_only_ci_high",
        "sensb15:fully_reproducible_september_balanced_supp_read_only_ci_high",
        "b15sep:fully_reproducible_september_balanced_with"]
miss = [k for k in need if k not in R]
if miss or ("fully_reproducible_september_pct", "ALL") not in sp:
    raise SystemExit("REFUSED: missing %s or the SPSS pooled row; values in %s" % (miss, WORK))

REG.set_deliverable(OUT)
recipe = ("the SPSS extraction of 7 December, which reports the population-weighted total for the "
          "ALL row where our files report the field-balanced mean of three fields. A-0132's sheet "
          "records these as different estimands.")
n = 0
for q, slug in (("fully_reproducible_september_pct", "pooled_september"),
                ("fully_reproducible_all_steps_pct", "pooled_all_steps")):
    if (q, "ALL") in sp:
        REG.emit(sp[(q, "ALL")][0], "title:%s" % slug, source_file=SPSS,
                 selector="SPSS %s, ALL row, the population-weighted total over the three fields" % q,
                 transform="round 2 percent", source_recipe=recipe); n += 1
if ("fully_reproducible_all_steps_pct", "ALL") in sp:
    REG.emit(sp[("fully_reproducible_all_steps_pct", "ALL")][1], "title:balanced_all_steps",
             source_file=SPSS, selector="our field-balanced mean under the all-steps rule, as the "
             "SPSS comparison table records it", transform="round 2 percent", source_recipe=recipe); n += 1
print("emitted %d rows" % n)

BOUNDS = [("September rule, field-balanced (the title's own figure)",
           R["results2:fully_reproducible_balanced"], R["results2:fully_reproducible_balanced_ci_high"]),
          ("supplements fully read only, 115 papers excluded",
           R["sensitivity:fully_reproducible_september_balanced_supp_read_only"],
           R["sensitivity:fully_reproducible_september_balanced_supp_read_only_ci_high"]),
          ("buffer rules (B15)", R["b15sep:fully_reproducible_september_balanced_with"], "not in the register"),
          ("buffer rules AND supplements fully read only",
           R["sensb15:fully_reproducible_september_balanced_supp_read_only"],
           R["sensb15:fully_reproducible_september_balanced_supp_read_only_ci_high"])]
def num(s):
    m = re.match(r"([\d.]+)", str(s))
    return float(m.group(1)) if m else None
breach = [b for b in BOUNDS if num(b[2]) is not None and num(b[2]) >= 10.0]
doc = ["Does the title survive the robustness checks?", "",
       "A-0208 item 2. Fully reproducible, field-balanced, upper 95 per cent bounds.", "",
       "%-54s %10s %14s" % ("basis", "point", "upper bound")]
for lab, pt, hi in BOUNDS:
    doc.append("%-54s %10s %14s" % (lab, pt, hi))
doc += ["", "pooled, not field-balanced (SPSS population-weighted total):",
        "   September rule   %s" % R.get("title:pooled_september", "-"),
        "   all-steps rule   %s" % R.get("title:pooled_all_steps", "-"),
        "   all-steps rule, our balanced mean   %s" % R.get("title:balanced_all_steps", "-"), "",
        "bounds reaching 10.0 per cent or more: %d" % len(breach)]
for lab, pt, hi in breach:
    doc.append("   %s: %s" % (lab, hi))
doc.append("")
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\n" + "\n".join(doc))
print("written: %s" % os.path.relpath(OUT, SHARE))
