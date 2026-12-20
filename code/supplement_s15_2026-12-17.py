# -*- coding: utf-8 -*-
"""A-0207 / A-0212: Table S15, the September [S29] values and why each differs.

September's own figures are read out of manuscript v0.4 by pattern in this run, not typed.
"""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
V04 = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WORK = os.path.expanduser("~/b15/s15_values_2026-12-17.txt")
txt = io.open(V04, encoding="utf-8", errors="replace").read()
m = re.search(r"([\d.]+)%\s+is September's primary set, which counts the six papers with no "
              r"antibodies as successes", txt)
if not m:
    raise SystemExit("REFUSED: v0.4 no longer carries the sentence that gives September's primary "
                     "set; not writing S15 from a remembered number")
sep_primary = float(m.group(1))
io.open(WORK, "w", encoding="utf-8").write("september primary set %.1f\n" % sep_primary)
print("working values: %s" % WORK)
print("   September's primary set, read from v0.4: %.1f%%" % sep_primary)
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get(k, "-")
need = ["results3:identify_every_antibody_share", "flow_cytometry:weighted_cancer",
        "flow_cytometry:unweighted_cancer_not_printed", "flow_cytometry:weighted_immunology",
        "flow_cytometry:unweighted_immunology_not_printed", "flow_cytometry:weighted_neuroscience",
        "flow_cytometry:unweighted_neuroscience_not_printed",
        "flow_cytometry:weighted_all_balanced", "flow_cytometry:unweighted_all_balanced_not_printed"]
miss = [k for k in need if k not in reg]
if miss:
    raise SystemExit("REFUSED: S15 needs register rows that are absent: %s; see %s" % (miss, WORK))
REG.set_deliverable(SUP)
if "s15:september_primary_set_pct" not in reg:
    REG.emit(sep_primary, "s15:september_primary_set_pct", source_file=V04,
             selector="the sentence in v0.4 giving September's primary set for identification",
             transform="percent",
             source_recipe="manuscript v0.4, read by pattern in this run; September's primary set "
                           "counted the six papers with no antibodies as successes.")
    print("emitted 1 row")
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get(k, "-")
lines = ["", "### Table S15. September's values, and why each differs from the printed figure", "",
         "Several quantities were first computed in September and are marked [S29] where they "
         "survive. This table is every one of them that differs from what the paper now prints, with "
         "the reason. **None of these is a correction of an error**: each is a different, defensible "
         "choice that was made earlier and has since been superseded by one the paper argues for.", "",
         "| Quantity | September | Printed | Why they differ |", "|---|---|---|---|",
         "| Identification, primary set | %s | %s | September counted the six papers with no "
         "antibodies as successes. The printed figure is computed on the 1,190 papers that have at "
         "least one primary antibody, so a paper with nothing to identify is outside the measure "
         "rather than a success within it. Table S8 sets out both gates. |"
         % (g("s15:september_primary_set_pct"), g("results3:identify_every_antibody_share")),
         "| Flow cytometry share, cancer | %s | %s | September's technique shares are unweighted "
         "protocol counts. The printed shares weight each protocol by its paper's sampling weight. |"
         % (g("flow_cytometry:unweighted_cancer_not_printed"), g("flow_cytometry:weighted_cancer")),
         "| Flow cytometry share, immunology | %s | %s | The same difference, and the largest of "
         "them: immunology's FACS protocols sit in papers with lower weights, so weighting moves the "
         "share by more than five points. |"
         % (g("flow_cytometry:unweighted_immunology_not_printed"),
            g("flow_cytometry:weighted_immunology")),
         "| Flow cytometry share, neuroscience | %s | %s | The same difference. |"
         % (g("flow_cytometry:unweighted_neuroscience_not_printed"),
            g("flow_cytometry:weighted_neuroscience")),
         "| Flow cytometry share, all fields | %s | %s | The field-balanced mean of the three, under "
         "each handling. |"
         % (g("flow_cytometry:unweighted_all_balanced_not_printed"),
            g("flow_cytometry:weighted_all_balanced")),
         "| Variance partition | September fit | 24,697-step refit | September's partition was fitted "
         "unweighted on the September scoring. The paper reports the refit on the current step "
         "corpus, in lme4 and ordinal, which is Table S9. The September fit is not printed. |",
         "| Comparison at a common technique mix | September-scored | not used | September's "
         "comparison was scored under the September kit. It is not carried forward and no version of "
         "it is printed. |", "",
         "**On prevalence and the technique shares.** September's prevalence and technique shares "
         "were taken from the September files rather than recomputed, which is why they carry the "
         "[S29] mark. The screening counts the paper now reports are recomputed from the draw and "
         "screening records; Table S-M1 gives those stage by stage.", "",
         "Rows: `s15:september_primary_set_pct`, `results3:identify_every_antibody_share`, and the "
         "eight `flow_cytometry:` rows, four weighted and four unweighted. The unweighted rows are "
         "in the register and marked `not_printed` precisely so this comparison can be made without "
         "a number appearing from nowhere.", "",
         "Sources: `FROM_AMIT/manuscript_sources/manuscript_v0.4_2026-12-10.md` for September's "
         "primary set; `analysis-files-2026-09-29/protocols.csv` for both flow-cytometry handlings.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S15 appended; supplement now %d bytes" % os.path.getsize(SUP))
