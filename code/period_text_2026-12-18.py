# -*- coding: utf-8 -*-
"""A-0221 item 3: the Methods sentence and the Results paragraph, built from register rows only."""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
OUT = os.path.join(HERE, "period_text_2026-12-18.md")
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get("period:" + k, None)
need = ["papers_2021_2023", "papers_2024_2025"]
for m in ("fully_reproducible", "steps_specified", "identified", "rrid"):
    need += ["%s_balanced_%s" % (m, s) for s in ("diff", "diff_lo", "diff_hi")]
miss = [k for k in need if g(k) is None]
if miss:
    raise SystemExit("REFUSED: the text needs rows that are absent: %s" % miss)
sgn = lambda k: ("+" if not g(k).startswith("-") else "") + g(k)
iv = lambda m: "%s to %s" % (g("%s_balanced_diff_lo" % m), g("%s_balanced_diff_hi" % m))
METHODS = (
 "**Publication periods.** The two sampling periods, 2021-2023 and 2024-2025, are compared "
 "descriptively on four measures: fully reproducible papers under the essential-steps rule, steps "
 "specified per protocol, primary antibodies identified, and primary antibodies with a "
 "resolvable RRID. The comparison was specified on 18 December 2026, after the main analysis was "
 "complete, and its design was fixed before any period figure was computed. Period is one of the "
 "sampling strata, so no reweighting was required. Each change is the later period minus the "
 "earlier, taken inside each bootstrap replicate so that one 95% percentile interval covers it, "
 "on the paper's own bootstrap of 2,000 replicates resampled within the 28 strata. Each measure "
 "also carries one design-based logistic regression of the outcome on period adjusted for field, "
 "reported in Table S17. These are four descriptive comparisons and no correction for multiplicity "
 "is applied.")
RESULTS = (
 "**Reporting by publication period (Table S17).** Comparing the %s papers published in 2021-2023 "
 "with the %s published in 2024-2025, identification improved and completeness did not. The share "
 "of primary antibodies identified rose by %s percentage points (%s), and the share carrying a "
 "resolvable RRID by %s points (%s), an interval that includes zero. Steps specified per protocol "
 "rose by a small %s points (%s). The share of fully reproducible papers changed by %s points "
 "(%s), an interval wide enough to include no change in either direction. The headline measure is "
 "a conjunction of identification and protocol completeness, so it can rise only as fast as its "
 "scarcer component; identification is not the scarce one, and over these two periods the "
 "completeness requirement continued to bind."
 % (g("papers_2021_2023"), g("papers_2024_2025"),
    sgn("identified_balanced_diff"), iv("identified"),
    sgn("rrid_balanced_diff"), iv("rrid"),
    sgn("steps_specified_balanced_diff"), iv("steps_specified"),
    sgn("fully_reproducible_balanced_diff"), iv("fully_reproducible")))
txt = ("# Period comparison: text for the manuscript (18 December 2026)\n\n"
       "Every number below is a register row under the `period:` prefix.\n\n"
       "## Methods, replacing \"The periods spread the sample over time; reporting is not compared "
       "between them.\"\n\n" + METHODS + "\n\n## Results, new section after Section 5 (Fields)\n\n"
       + RESULTS + "\n")
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write(txt)
print(txt)
