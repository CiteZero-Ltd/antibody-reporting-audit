# -*- coding: utf-8 -*-
"""A-0190 item 4: emit Section 9 from the refit. Amit's choice: the paper prints the refit, n = 24,697.

Sources, both hashed in the manifest written beside this script:
  b13_R_run_2026-12-14/b13_variance_refit_results_2026-12-14.csv      the 10 binary rows
  b13_R_run_2026-12-14/b13_section9_ordinal_partition_2026-12-14.csv  the 2 ordinal rows
Nothing is hand-typed: every value is read from those files in this run.
"""
import csv, hashlib, importlib.util, io, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
GUARD = load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
VAL = os.path.join(os.path.dirname(HERE), "11_manual_check", "validation")
RUN = os.path.join(VAL, "b13_R_run_2026-12-14")
BIN = os.path.join(RUN, "b13_variance_refit_results_2026-12-14.csv")
ORD = os.path.join(RUN, "b13_section9_ordinal_partition_2026-12-14.csv")
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
b = list(csv.DictReader(io.open(BIN, encoding="utf-8-sig")))
o = list(csv.DictReader(io.open(ORD, encoding="utf-8-sig")))
if len(b) != 10 or len(o) != 2:
    sys.exit("REFUSED: expected 10 binary and 2 ordinal rows, got %d and %d" % (len(b), len(o)))
N = "24697"
for r in b + o:
    if str(r["n_obs"]).strip() != N:
        sys.exit("REFUSED: a row has n_obs %r, not %s" % (r["n_obs"], N))

def slug(s):
    s = s.lower().replace("+", "").replace("(", "").replace(")", "").replace("=", "")
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")

OUT = os.path.join(VAL, "results_section_9_variance_2026-12-15.txt")
if os.path.exists(OUT):
    sys.exit("REFUSED: the deliverable exists")
SHARES = ("share_fixed", "share_journal", "share_paper", "share_protocol", "share_within")
ICCS = ("icc_journal", "icc_paper_incl_journal", "icc_protocol_incl_above")
lines, n_emitted = [], 0
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    REG.set_deliverable(OUT)
    f.write("Section 9: the variance partition, refitted on the step file (A-0190 item 4)\n")
    f.write("n = 24,697 for every model. Shares are percentages of the total, the logistic\n")
    f.write("residual included in the denominator.\n\n")
    def emit(val, loc, src, sel):
        global n_emitted
        REG.emit(val, loc, source_file=src, selector=sel, transform="round 1",
                 source_recipe="read from the R output CSV written in Amit's session on 2026-12-14")
        n_emitted += 1
    for r in b:
        key = "%s_%s" % (slug(r["outcome"]), slug(r["model"]))
        f.write("%-12s %-32s " % (r["outcome"], r["model"]))
        for c in SHARES + ICCS:
            emit(float(r[c]), "results9:%s_%s" % (key, c), BIN,
                 "row outcome=%s model=%s, column %s" % (r["outcome"], r["model"], c))
            f.write("%s %s  " % (c.replace("share_", "").replace("icc_", "icc:"), r[c]))
        f.write("\n")
    for r in o:
        key = slug(r["model"])
        f.write("%-12s %-32s " % ("ordinal", r["model"]))
        for c in SHARES:
            emit(float(r[c]), "results9:ordinal_%s_%s" % (key, c), ORD,
                 "row model=%s, column %s" % (r["model"], c))
            f.write("%s %s  " % (c.replace("share_", ""), r[c]))
        f.write("\n")
    REG.emit(int(N), "results9:n_obs", source_file=BIN,
             selector="column n_obs, identical on all 12 rows of both files",
             transform="integer",
             source_recipe="read from the R output CSVs written in Amit's session on 2026-12-14")
    n_emitted += 1
    f.write("\nn_obs 24,697 on all twelve rows of both files.\n")
print("deliverable %s" % os.path.basename(OUT))
print("register rows emitted this run: %d" % n_emitted)
print("binary sha256 %s" % sha(BIN)[:20])
print("ordinal sha256 %s" % sha(ORD)[:20])
