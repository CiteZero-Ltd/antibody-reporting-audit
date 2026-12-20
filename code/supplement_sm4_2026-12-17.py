# -*- coding: utf-8 -*-
"""A-0207: S-M4, statistical analysis and verification."""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WDR = os.path.join(ROOT, "12_manuscript", "register_withdrawn_2026-12-16.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/sm4_values_2026-12-17.txt")
rows = list(csv.DictReader(io.open(REGCSV, encoding="utf-8")))
wdr = list(csv.DictReader(io.open(WDR, encoding="utf-8-sig")))
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in rows if ":" in r["location"]}
g = lambda k: reg.get(k, "-")
need = ["estimation:bootstrap_replicates", "estimation:bootstrap_strata",
        "estimation:bootstrap_seed_ungrouped", "methods:spss_version",
        "methods:spss_estimates_extracted", "checked:n_step_rows", "section5:field_wald_f",
        "s14:cells_compared", "s14:largest_difference"]
miss = [k for k in need if k not in reg]
deliv = sorted({r["location"].split(":", 1)[0] for r in rows})
io.open(WORK, "w", encoding="utf-8").write("register rows %d | deliverables %d | withdrawn %d\n"
                                           "missing %s\n" % (len(rows), len(deliv), len(wdr), miss))
print("working values: %s" % WORK)
if miss:
    raise SystemExit("REFUSED: S-M4 needs register rows that are absent: %s; see %s" % (miss, WORK))
print("   register %d rows across %d deliverables; withdrawn file %d rows"
      % (len(rows), len(deliv), len(wdr)))
REG.set_deliverable(SUP)
reg0 = {r["location"].split(":", 1)[1] for r in rows if ":" in r["location"]}
for slug, v, sel, src in (("register_rows", len(rows), "rows in the number register", REGCSV),
                          ("register_deliverables", len(deliv),
                           "distinct deliverables the register's locations name", REGCSV),
                          ("withdrawn_rows", len(wdr),
                           "rows in the withdrawn-numbers file", WDR)):
    if "sm4:%s" % slug not in reg0:
        REG.emit(v, "sm4:%s" % slug, source_file=src, selector=sel, transform="integer",
                 source_recipe="the register and the withdrawn-numbers file, counted directly.")
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get(k, "-")
lines = ["", "## S-M4. Statistical analysis and verification", "",
         "### Interval estimation", "",
         "Every interval in the paper is a percentile bootstrap interval from **%s replicates** at "
         "**seed %s**, resampling clusters with replacement within each of the **%s (field, sampling "
         "cell) strata**. The unit resampled is the paper, so protocols and reagents move with their "
         "paper and the dependence between them is preserved. Where a quantity is reported for all "
         "fields together it is the **field-balanced mean** of the three fields, not a "
         "population-weighted total; these are different estimands and the paper does not mix them."
         % (g("estimation:bootstrap_replicates"), g("estimation:bootstrap_seed_ungrouped"),
            g("estimation:bootstrap_strata")), "",
         "The seed is printed without digit grouping because it is an identifier rather than a "
         "quantity.", "",
         "### Models", "",
         "- **Journal requirements (Section 8).** Five models, reported in Table S6 and listed again "
         "in Table S14: identification at paper and antibody level, validation at antibody level, "
         "and whether an identifier is obtainable and machine-resolvable. These were fitted in SPSS "
         "by R.B. and the values the paper prints are read from that output.",
         "- **Variance partition (Section 9).** Fitted on the **%s step rows** of the current corpus, "
         "in R with lme4 and ordinal, dividing the variation between the fixed part and four levels: "
         "journal, paper, protocol, and the residual within a protocol. Table S9. The September fit "
         "it replaces is recorded in Table S15." % g("checked:n_step_rows"),
         "- **Field differences (Section 5).** A design-based test of whether the fully reproducible "
         "share differs between fields, Wald F = %s on %s and %s degrees of freedom."
         % (g("section5:field_wald_f"), g("section5:field_wald_df1"), g("section5:field_wald_df2")),
         "", "### The SPSS check", "",
         "The analysis was recomputed independently in **SPSS %s** by R.B. and compared with our "
         "files quantity by quantity: **%s estimates extracted**, **%s quantity-by-arm cells "
         "compared**, every per-field difference zero to four decimals. The largest difference, %s, "
         "falls on an ALL row, where SPSS reports the population-weighted total and our files report "
         "the field-balanced mean; that is the estimand difference described above and not a "
         "disagreement. Table S14 lists every cell. The syntax and the output file are in the "
         "deposit." % (g("methods:spss_version"), g("methods:spss_estimates_extracted"),
                       g("s14:cells_compared"), g("s14:largest_difference")), "",
         "### Software", "",
         "| Component | Version |", "|---|---|",
         "| Python | %s |" % g("methods:version_python"),
         "| NumPy | %s |" % g("methods:version_numpy"),
         "| SciPy | %s |" % g("methods:version_scipy"),
         "| pandas | %s |" % g("methods:version_pandas"),
         "| statsmodels | %s |" % g("methods:version_statsmodels"),
         "| SPSS | %s |" % g("methods:spss_version"),
         "| R | lme4 and ordinal, for the variance partition |", "",
         "The reading itself was done by two model versions, **%s records by one and %s by the "
         "other**, with %s carrying no stored model; %s distinct prompt versions appear in the "
         "snapshot. The Use of AI section gives the full account."
         % (g("methods:records_claude_opus_5"), g("methods:records_claude_opus_5_5"),
            g("methods:records_model_absent"), g("methods:prompt_versions_distinct")), "",
         "### The number register", "",
         "Every number the paper and this supplement print, other than the listing cells each table "
         "names its source for, carries a row in `numbers_register_2026-12-12.csv`: **%s rows across "
         "%s deliverables**. A row gives the number as printed, where it appears, the file it came "
         "from, the selector within that file, the transformation applied, the script that emitted "
         "it and the hash of the source at the time."
         % (g("sm4:register_rows"), g("sm4:register_deliverables")), "",
         "A checker runs over the register and will not pass unless: every location is unique, so no "
         "two numbers claim the same place; every named deliverable exists; every `source_file` "
         "resolves; and **every printed value re-formats from its own stored raw value under its own "
         "transformation**, which is what stops a figure drifting from the number behind it.", "",
         "Numbers that were printed and later superseded are not deleted. They move to "
         "`register_withdrawn_2026-12-16.csv`, **%s rows**, each with the reason it was withdrawn and "
         "the row that replaced it, so a reader of an earlier draft can trace any figure forward."
         % g("sm4:withdrawn_rows"), "",
         "Rows: `estimation:bootstrap_replicates`, `estimation:bootstrap_strata`, "
         "`estimation:bootstrap_seed_ungrouped`, `checked:n_step_rows`, `section5:field_wald_f` and "
         "its two degrees of freedom, `methods:spss_version`, `methods:spss_estimates_extracted`, "
         "`s14:cells_compared`, `s14:largest_difference`, the five `methods:version_*` rows, the four "
         "`methods:records_*` and `methods:prompt_versions_distinct`, and `sm4:register_rows`, "
         "`sm4:register_deliverables`, `sm4:withdrawn_rows`.", "",
         "Sources: `12_manuscript/numbers_register_2026-12-12.csv`; "
         "`register_withdrawn_2026-12-16.csv`; `reread_v2/full/REREAD_SPSS_EXTRACTION_2026-12-07.md`; "
         "`section8_fold_2026-12-15b.spv`.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S-M4 appended; supplement now %d bytes" % os.path.getsize(SUP))
