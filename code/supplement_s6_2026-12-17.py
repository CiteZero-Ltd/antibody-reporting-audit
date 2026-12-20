# -*- coding: utf-8 -*-
"""A-0207 item 5: S6, the journal-requirement models, with the encouraged journals apart.

A-0142 item 1 already fixed the comparison as required against none, with the encouraged journals
reported separately and in neither group. The five model odds ratios are already in the register; the
encouraged group's descriptive shares are not, so they are emitted here from the file that computed
them. Values reach disk before any exit.
"""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SRC = os.path.join(HERE, "expected_P12_P13_output_2026-12-07.txt")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s6_values_2026-12-17.txt")
txt = io.open(SRC, encoding="utf-8", errors="replace").read()
enc = re.findall(r"encouraged only, reported apart\s+([\d.]+)\s+(\d+)\s+([\d.]+)", txt)
io.open(WORK, "w", encoding="utf-8").write("encouraged rows %s\n" % enc)
print("working values: %s" % WORK)
if len(enc) != 2:
    raise SystemExit("REFUSED: found %d encouraged lines, expected 2 (antibody and paper level); "
                     "values in %s" % (len(enc), WORK))
REG.set_deliverable(SUP)
recipe = ("expected_P12_P13_output_2026-12-07.txt, the weighted subpopulation means A-0142 item 1 "
          "fixed: required against none, with the encouraged journals reported apart and in neither "
          "group. The odds ratios in the same table are the Section 8 models already in the register.")
n = 0
for (share, rows, popw), lvl in zip(enc, ("antibody", "paper")):
    REG.emit(float(share), "s6:encouraged_%s_level_share" % lvl, source_file=SRC,
             selector="weighted share for the encouraged-only journals, %s level, over %s rows"
                      % (lvl, rows), transform="round 1 percent", source_recipe=recipe); n += 1
    REG.emit(float(rows), "s6:encouraged_%s_level_n" % lvl, source_file=SRC,
             selector="unweighted rows in the encouraged-only group, %s level" % lvl,
             transform="integer", source_recipe=recipe); n += 1
print("emitted %d encouraged-group rows" % n)
R = {x["location"].split(":", 1)[1]: x["number_as_printed"]
     for x in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                                     encoding="utf-8")) if ":" in x["location"]}
MODELS = [("identification, paper level", "identification_paper_level"),
          ("identification, antibody level", "identification_antibody_level"),
          ("validation, antibody level", "validation_antibody_level"),
          ("identifier obtainable", "obtainable"),
          ("identifier machine-resolvable", "machine_resolvable")]
miss = [k for _, k in MODELS if "results8:%s_or" % k not in R]
if miss:
    raise SystemExit("REFUSED: the register lacks odds ratios for %s; values in %s" % (miss, WORK))
lines = ["", "### Table S6. Journal requirements: every model in Section 8", "",
         "Odds ratios for the journal's own rule, required against states none. Following A-0142 item 1, "
         "the journals that only encourage are reported apart and are in neither group.", "",
         "| Model | Odds ratio | 95% interval |", "|---|---|---|"]
for lab, k in MODELS:
    lines.append("| %s | %s | [%s to %s] |"
                 % (lab, R["results8:%s_or" % k], R["results8:%s_ci_low" % k], R["results8:%s_ci_high" % k]))
lines += ["", "**The encouraged-only journals, reported apart.** Weighted share with a resolving "
          "identifier: %s at antibody level over %s rows, and %s at paper level over %s papers. For "
          "comparison the required group is 80.3 per cent and the states-none group 50.0 per cent at "
          "antibody level, so the encouraged journals sit between the two."
          % (R["s6:encouraged_antibody_level_share"], R["s6:encouraged_antibody_level_n"],
             R["s6:encouraged_paper_level_share"], R["s6:encouraged_paper_level_n"]), "",
          "Validation has no encouraged group: the journals' validation rules are required or none.", "",
          "Rows: `results8:<model>_or`, `_ci_low`, `_ci_high`; `s6:encouraged_<level>_level_share` and "
          "`_n`. Sources: the Section 8 model fits, and `%s`." % os.path.basename(SRC), ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S6 appended; supplement now %d bytes" % os.path.getsize(SUP))
