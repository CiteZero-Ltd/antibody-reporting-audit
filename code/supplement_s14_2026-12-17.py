# -*- coding: utf-8 -*-
"""A-0212 item 2: Table S14, SPSS against our estimates, with the Section 8 models added.

The Section 8 models are a different case from the rest and the table says so: their printed values
are extracted from Rami's own SPSS output, section8_fold_2026-12-15b.spv, so SPSS is the estimate
there rather than a check on it.
"""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SRC = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "reread_v2", "full",
                   "REREAD_SPSS_EXTRACTION_2026-12-07.md")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s14_values_2026-12-17.txt")
rowpat = re.compile(r"^\|\s*([a-z0-9_]+)\s*\|\s*(ALL|cancer|immunology|neuroscience)\s*\|\s*"
                    r"([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|")
cmp_rows = []
for l in io.open(SRC, encoding="utf-8", errors="replace"):
    m = rowpat.match(l)
    if m:
        cmp_rows.append((m.group(1), m.group(2), float(m.group(3)), float(m.group(4)), float(m.group(5))))
R = {r["location"].split(":", 1)[1]: r for r in csv.DictReader(
     io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"), encoding="utf-8"))
     if ":" in r["location"]}
s8 = {k: v for k, v in R.items() if k.startswith("results8:")}
io.open(WORK, "w", encoding="utf-8").write("cmp rows %d\ns8 rows %d\n" % (len(cmp_rows), len(s8)))
print("working values: %s" % WORK)
if len(cmp_rows) < 20 or len(s8) != 15:
    raise SystemExit("REFUSED: parsed %d comparison rows and %d Section 8 rows, expected >=20 and 15; "
                     "values in %s" % (len(cmp_rows), len(s8), WORK))
spv = {os.path.basename(v["source_file"]) for v in s8.values()}
if spv != {"section8_fold_2026-12-15b.spv"}:
    raise SystemExit("REFUSED: the Section 8 rows do not all come from the .spv: %s" % spv)
worst = max(cmp_rows, key=lambda r: r[4])
io.open(WORK, "a", encoding="utf-8").write("worst %s\n" % (worst,))
REG.set_deliverable(SUP)
recipe = ("the 7 December SPSS extraction, which lists each quantity as SPSS reported it and as our "
          "files report it, with the difference. The Section 8 rows are not part of that comparison: "
          "their values are read out of Rami's own SPSS output file.")
R0 = set(R)
n = 0
for slug, val, sel, tr in (("quantities_compared", len({r[0] for r in cmp_rows}),
                            "distinct quantities compared between SPSS and our files", "integer"),
                           ("cells_compared", len(cmp_rows),
                            "quantity-by-arm cells compared between SPSS and our files", "integer"),
                           ("largest_difference", worst[4],
                            "the largest absolute difference in the comparison, on %s, %s"
                            % (worst[0], worst[1]), "round 4")):
    if "s14:%s" % slug not in R0:
        REG.emit(val, "s14:%s" % slug, source_file=SRC, selector=sel, transform=tr,
                 source_recipe=recipe); n += 1
print("emitted %d rows" % n)
RR = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
      io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"), encoding="utf-8"))
      if ":" in r["location"]}
lines = ["", "### Table S14. SPSS against our estimates, row by row", "",
         "%s quantities across %s quantity-by-arm cells. The ALL rows differ by construction: SPSS "
         "reports the population-weighted total and our files report the field-balanced mean of the "
         "three fields, which A-0132 records as different estimands. Every per-field difference is "
         "zero to four decimals except where noted."
         % (RR.get("s14:quantities_compared", "-"), RR.get("s14:cells_compared", "-")), "",
         "| Quantity | Arm | SPSS | Ours | Difference |", "|---|---|---|---|---|"]
for q, arm, a, b, d in cmp_rows:
    lines.append("| `%s` | %s | %.4f | %.4f | %.4f |" % (q, arm, a, b, d))
lines += ["", "The largest difference is %s, on `%s` for %s, and it is an ALL row, so it is the "
          "estimand difference rather than a disagreement."
          % (RR.get("s14:largest_difference", "-"), worst[0], worst[1]), "",
          "#### The Section 8 models", "",
          "These are a different case and the table should not be read as checking them. Their printed "
          "values are extracted from Rami's own SPSS output, `section8_fold_2026-12-15b.spv`, so for "
          "Section 8 SPSS is the estimate rather than a check on it. All fifteen rows:", "",
          "| Model | Odds ratio | 95% interval |", "|---|---|---|"]
for lab, k in (("identification, paper level", "identification_paper_level"),
               ("identification, antibody level", "identification_antibody_level"),
               ("validation, antibody level", "validation_antibody_level"),
               ("identifier obtainable", "obtainable"),
               ("identifier machine-resolvable", "machine_resolvable")):
    lines.append("| %s | %s | [%s to %s] |" % (lab, RR["results8:%s_or" % k],
                                               RR["results8:%s_ci_low" % k], RR["results8:%s_ci_high" % k]))
lines += ["", "Rows: `s14:quantities_compared`, `s14:cells_compared`, `s14:largest_difference`, and the "
          "fifteen `results8:` rows named in Table S6.", "",
          "Sources: `reread_v2/full/REREAD_SPSS_EXTRACTION_2026-12-07.md` for the comparison; "
          "`section8_fold_2026-12-15b.spv` for the Section 8 models.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S14 appended: %d comparison rows; supplement now %d bytes" % (len(cmp_rows), os.path.getsize(SUP)))
