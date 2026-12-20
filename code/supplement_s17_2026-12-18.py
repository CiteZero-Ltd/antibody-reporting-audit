# -*- coding: utf-8 -*-
"""A-0221 item 3: Table S17, reporting by publication period."""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get("period:" + k, "-")
M = [("fully_reproducible", "Fully reproducible, essential-steps rule", "papers", "1,190 papers"),
     ("steps_specified", "Steps specified", "protocols", "3,649 protocols"),
     ("identified", "Primary antibodies identified", "antibodies", "20,004 primaries"),
     ("rrid", "Primary antibodies with a resolvable RRID", "antibodies", "19,825 primaries")]
FL = [("cancer", "Cancer"), ("immunology", "Immunology"), ("neuroscience", "Neuroscience"),
      ("balanced", "All fields")]
need = ["%s_%s_%s" % (m, f, s) for m, _, _, _ in M for f, _ in FL
        for s in ("2021_2023", "2024_2025", "diff", "diff_lo", "diff_hi")]
miss = [k for k in need if "period:%s" % k not in reg]
if miss:
    raise SystemExit("REFUSED: %d period rows the table needs are absent, e.g. %s" % (len(miss), miss[:3]))
print("   all %d period cells present" % len(need))
lines = ["", "### Table S17. Reporting by publication period", "",
         "The two sampling periods compared descriptively. **This comparison was specified on 18 "
         "December 2026, after the main analysis**, and the design fixed before any period figure "
         "was computed. Period is one of the sampling strata, so no reweighting was needed: there "
         "are %s papers in 2021-2023 and %s in 2024-2025."
         % (g("papers_2021_2023"), g("papers_2024_2025")), "",
         "Intervals are percentile bootstrap, 2,000 replicates, seed 20261204, papers resampled "
         "within the 28 (field, sampling cell) strata. **The difference is taken inside each "
         "replicate**, so the interval on it is a single interval and not the gap between two.", ""]
for key, lab, unit, basis in M:
    lines += ["#### %s" % lab, "",
              "| Field | 2021-2023 | 2024-2025 | Change | 95% interval on the change |",
              "|---|---|---|---|---|"]
    for f, flab in FL:
        lines.append("| %s | %s | %s | %s%s | %s to %s |"
                     % (flab, g("%s_%s_2021_2023" % (key, f)), g("%s_%s_2024_2025" % (key, f)),
                        "+" if not g("%s_%s_diff" % (key, f)).startswith("-") else "",
                        g("%s_%s_diff" % (key, f)), g("%s_%s_diff_lo" % (key, f)),
                        g("%s_%s_diff_hi" % (key, f))))
    lines += ["", "Basis: %s, unit the %s." % (basis, unit[:-1]), ""]
lines += ["#### The four tests", "",
          "One design-based logistic regression per measure, the outcome on period adjusted for "
          "field, cluster-robust by paper. Steps are modelled at step level with protocols "
          "clustered in papers. Four descriptive comparisons, reported whatever they show, with no "
          "correction for multiplicity.", "",
          "| Measure | Odds ratio, later period | 95% interval |", "|---|---|---|"]
for key, lab, _, _ in M:
    lines.append("| %s | %s | %s to %s |" % (lab, g("%s_or" % key), g("%s_or_lo" % key),
                                             g("%s_or_hi" % key)))
lines += ["", "**A note on these odds ratios.** Two things limit them. For steps specified the "
          "bootstrap interval on the change excludes zero while the odds ratio's interval includes "
          "one; the two use different variance approaches, the bootstrap resampling papers within "
          "the strata and the regression clustering by paper without the stratification. And the "
          "fitting routine reports that its cluster-robust covariance is not fully supported "
          "together with frequency weights. The changes and their bootstrap intervals above are "
          "the paper's own approach and are what the text reports; these odds ratios are given as "
          "descriptive effect sizes.", "",
          "Rows: the 94 `period:` rows.", "",
          "Sources: `analysis-files-2026-09-29/papers.csv` for period, field, stratum and weight; "
          "the scoring kit for the per-paper reproducibility flags; `steps.csv` grouped on "
          "`protocol_key`; `antibodies_with_reagent_class_2026-12-17.csv` for the primaries, with "
          "in-house primaries outside the RRID denominator.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S17 appended; supplement now %d bytes" % os.path.getsize(SUP))
