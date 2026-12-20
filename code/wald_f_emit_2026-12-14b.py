# -*- coding: utf-8 -*-
"""Successor b: the same three Wald F numbers with the printed form the manuscript uses.

The a deliverable's `integer` transform renders the denominator df as "1,161" with a thousands
separator. The manuscript writes F(2, 1161), and the register's number_as_printed is what the
manuscript is checked against, so a separator there would propagate into the paper or raise a false
mismatch. The three a rows are removed by their location prefix and re-emitted with `round 0`.
The a deliverable stays byte-unchanged as the record of the readout."""
import csv, hashlib, importlib.util, io, os, struct, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = _load("register_lib", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
SH = os.path.dirname(HERE)
SPV = os.path.join(SH, "11_manual_check", "validation", "stats_pack_2026-12-06", "spss_run_RB",
                   "rerun_2026-12-07", "output_full_2026-12-10_fingerprinted.spv")
PAPERS = os.path.join(SH, "11_manual_check", "validation", "stats_pack_2026-12-07b", "papers.csv")
OUT = os.path.join(HERE, "results_section5_wald_f_2026-12-14b.txt")
OLD = "results_section5_wald_f_2026-12-14.txt:section5:field_wald_"
MEMBER = "00000000075_lightTableData.bin"
if os.path.exists(OUT):
    sys.exit("REFUSED: the b deliverable exists")

data = zipfile.ZipFile(SPV).read(MEMBER)
cells = [struct.unpack_from("<d", data, o)[0] for o in (2511, 2533, 2555, 2577, 2599, 2621, 2643, 2665, 2687)]
df1, df2, F = cells[0:3], cells[3:6], cells[6:9]
if df1 != [2.0, 1.0, 2.0] or df2 != [1161.0, 1162.0, 1161.0] or abs(F[0] - F[2]) > 1e-9:
    sys.exit("REFUSED: the table no longer reads as expected")
papers = list(csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace")))
design = sum(1 for r in papers if str(r["identifies_every_primary"]).strip() != "") \
    - len({r["stratum"] for r in papers})
for a, b in zip(df1, df2):
    if design - int(a) + 1 != int(b):
        sys.exit("REFUSED: the df formula no longer closes")

rows = REG.rows(REG.REGISTER)
bad = [r for r in rows if r["location"].startswith(OLD)]
if len(bad) != 3:
    sys.exit("REFUSED: %d rows match the a prefix, expected 3" % len(bad))
keep = [r for r in rows if not r["location"].startswith(OLD)]
with GUARD.open_for_write(REG.REGISTER, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, REG.COLS, lineterminator="\n"); w.writeheader(); w.writerows(keep)
print("removed %d rows; register now %d" % (len(bad), len(keep)))

RECIPE = ("read from %s, member %s, the CSLogistic Tests of Model Effects table whose dependent "
          "variable is fully_reproducible_september and whose only effect is field, so this is a "
          "field Wald F and not a technique one. The denominator df is confirmed against the output "
          "rather than asserted: the table carries 1161 on both two-df rows and 1162 on the one-df "
          "intercept, and design df minus numerator df plus one reproduces every row, the design df "
          "being clusters minus strata, 1190 minus 28, counted in this run from papers.csv. 1190 is "
          "the analysis basis because the 10 papers holding no primary have an undefined "
          "identification and drop out, the same basis the dependent variable itself uses. Printed "
          "with round 0 on the df so no thousands separator reaches the manuscript."
          % (os.path.basename(SPV), MEMBER))
emit = [(F[2], "section5:field_wald_f", "round 2", "field effect, Wald F"),
        (df1[2], "section5:field_wald_df1", "round 0", "field effect, numerator df"),
        (df2[2], "section5:field_wald_df2", "round 0", "field effect, denominator df")]
L = ["# Section 5: the field Wald F, printed as the manuscript prints it", "",
     "Supersedes results_section5_wald_f_2026-12-14.txt, whose df carried a thousands separator.",
     "Source: %s" % os.path.basename(SPV), "sha256 %s" % sha(SPV), "member: %s" % MEMBER,
     "procedure: CSLogistic, dependent fully_reproducible_september, effect field", ""]
for v, loc, t, _s in emit:
    L.append("%-34s %s" % (loc, REG.fmt(v, t)))
L.append("")
L.append("For the record, the whole table as read: (Corrected Model) F %.6f df 2 and 1161; "
         "(Intercept) F %.6f df 1 and 1162; field F %.6f df 2 and 1161." % (F[0], F[1], F[2]))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
REG.set_deliverable(OUT)
for v, loc, t, sel in emit:
    print("  emitted %-28s %s" % (loc, REG.emit(v, loc, source_file=SPV, selector=sel,
                                                transform=t, source_recipe=RECIPE)))
print("register now %d" % len(REG.rows(REG.REGISTER)))
MP = os.path.join(HERE, "SHA256SUMS_2026-12-14_section5_wald_f_b.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/00_CONTROL/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    f.write("%s  %s%s\n" % (sha(OUT), pre, os.path.basename(OUT)))
    f.write("%s  %s%s\n" % (sha(os.path.abspath(__file__)), pre, os.path.basename(__file__)))
print("deliverable %s sha256 %s" % (os.path.basename(OUT), sha(OUT)[:20]))
