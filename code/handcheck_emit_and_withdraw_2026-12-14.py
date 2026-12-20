# -*- coding: utf-8 -*-
"""A-0188 item 2: emit the hand-check result, counted from Amit's ruled file, with exact intervals
recomputed here. A-0187 item 1: withdraw RUN_FOR_RAMI_B13_2026-12-14.md in a successor."""
import csv, collections, hashlib, importlib.util, io, os, re, subprocess, sys, datetime
from scipy.stats import beta
HERE = os.path.dirname(os.path.abspath(__file__))
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = _load("register_lib", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
VAL = os.path.join(os.path.dirname(HERE), "11_manual_check", "validation")
RULED = os.path.join(VAL, "b15_handcheck_sample_2026-12-14b_RULED_2026-12-14.csv")
WANT = "1da151bbee2347fa577c062d434b54b8f30b2be35d589ea3c4030649767dab55"
OUT = os.path.join(HERE, "results_b15_handcheck_2026-12-14.txt")
SEED = 20261214
if os.path.exists(OUT):
    sys.exit("REFUSED: the deliverable exists")
if not os.path.exists(RULED):
    sys.exit("REFUSED: the ruled hand-check file is not where A-0188 says it is: %s" % RULED)
got = sha(RULED)
if got != WANT:
    sys.exit("REFUSED: the ruled file hashes to %s, not the %s A-0188 states" % (got[:16], WANT[:16]))
print("ruled file verified against the sha256 A-0188 states")

rows = list(csv.DictReader(io.open(RULED, encoding="utf-8-sig", errors="replace")))
col = [c for c in rows[0] if "right" in c.lower() or "correct" in c.lower()]
if not col:
    sys.exit("REFUSED: no verdict column; columns are %s" % list(rows[0]))
VC = col[0]
print("verdict column: %r | values: %s" % (VC, dict(collections.Counter(r[VC].strip().lower() for r in rows))))
yes = lambda v: v.strip().lower() in ("y", "yes", "1", "true", "correct")
perm = [r for r in rows if r["slot"] == "permeabilization"]
blok = [r for r in rows if r["slot"] == "blocking"]
groups = [("both", rows), ("permeabilisation", perm), ("blocking_d5", blok)]
for name, g in groups:
    print("  %-18s %d checked, %d correct" % (name, len(g), sum(1 for r in g if yes(r[VC]))))
if len(rows) != 20 or len(perm) != 8 or len(blok) != 12:
    sys.exit("REFUSED: the sample is %d rows, %d permeabilisation and %d blocking"
             % (len(rows), len(perm), len(blok)))
for name, g in groups:
    if sum(1 for r in g if yes(r[VC])) != len(g):
        sys.exit("REFUSED: %s is not unanimous; this script only emits a k==n result" % name)

RECIPE = ("Amit's hand check of the B15 application, counted from "
          "b15_handcheck_sample_2026-12-14b_RULED_2026-12-14.csv, whose sha256 is verified in this "
          "run against the value A-0188 states. The sample is 20 protocols drawn with seed %d from "
          "the 89 the two buffer rules change, 8 permeabilisation and 12 blocking. The interval is "
          "the exact Clopper-Pearson two-sided 95 per cent interval; with k equal to n its lower end "
          "is 0.025 to the power one over n, and it is computed here with scipy.stats.beta.ppf as "
          "A-0113 requires." % SEED)
L = ["# B15 hand check: Amit's verdict, counted from the ruled file", "",
     "Source: b15_handcheck_sample_2026-12-14b_RULED_2026-12-14.csv, sha256 verified in this run.", ""]
vals = []
for name, g in groups:
    n = len(g); k = sum(1 for r in g if yes(r[VC]))
    lo = beta.ppf(0.025, k, n - k + 1) if k < n else 0.025 ** (1.0 / n)
    chk = 0.025 ** (1.0 / n)
    if abs(lo - chk) > 1e-12:
        sys.exit("REFUSED: the two routes to the k==n lower bound disagree: %r vs %r" % (lo, chk))
    L.append("%-34s %d of %d, lower bound %.4f" % (name, k, n, 100.0 * lo))
    vals.append((k, "handcheck:%s_correct" % name, "round 0", "%s: protocols the rule was applied correctly to" % name))
    vals.append((n, "handcheck:%s_checked" % name, "round 0", "%s: protocols checked" % name))
    vals.append((100.0 * lo, "handcheck:%s_ci_low" % name, "round 1 percent",
                 "%s: exact lower bound" % name))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
REG.set_deliverable(OUT)
for v, loc, t, sel in vals:
    print("  emitted %-40s %s" % (loc, REG.emit(v, loc, source_file=RULED, selector=sel,
                                                transform=t, source_recipe=RECIPE)))
print("register now %d" % len(REG.rows(REG.REGISTER)))

# ---- A-0187 item 1: withdraw the run file ----
SUCC = os.path.join(HERE, "RUN_FOR_RAMI_B13_2026-12-14_SUPERSEDED.md")
if os.path.exists(SUCC):
    sys.exit("REFUSED: the withdrawal exists")
w = """# WITHDRAWN: RUN_FOR_RAMI_B13_2026-12-14.md must not be acted on

**Superseded by A-0187 items 1 and 2.** The original file stays byte-unchanged at sha256 `%s` as the
record of what was sent. Nothing in it should be run.

Three reasons, all of them faults in what I wrote:

1. **R does not run on Rami's side at all.** R runs in Amit's session, which has R 4.3.3, lme4
   1.1.35.1, ordinal 2023.12.4 and openssl 2.1.1. Rami runs SPSS only. The run file was built on the
   wrong division of work.
2. **Both R scripts were broken and I had never executed them.**
   `b13_variance_refit_2026-12-14.R` line 61 contains `%%*%%`, a Python string-escaping artefact that
   is a syntax error in R, so the script stopped before fitting anything.
   `b13_journal_policy_models_2026-12-14.R` carries the same doubling through its sprintf formats and
   would have printed the format text in place of the numbers.
3. **The run file asserted a guard that does not exist.** It told Rami that the R scripts check their
   input's hash and stop on a mismatch. `b13_journal_policy_models_2026-12-14.R` contains no hash
   check at all, only a comment recording the expected value, and the refit's check could not pass
   because of how it compared the hash. A reader would have trusted a protection that was not there.

**The rule from A-0187 item 2 is adopted:** no script goes to Rami, or into a run file, unless it has
been executed end to end by whoever wrote it or by Amit's session. A script delivered unrun is a
draft and is labelled one.

The replacement, covering the policy CSLOGISTIC for both outcomes, the antibody GENLINMIXED and the
step GENLINMIXED for Section 9, is prepared under A-0187 item 4 and will say plainly which parts
cannot be tested without SPSS.
""" % sha(os.path.join(HERE, "RUN_FOR_RAMI_B13_2026-12-14.md"))
if "—" in w:
    sys.exit("REFUSED: em dash")
with GUARD.open_for_write(SUCC, "w", encoding="utf-8") as f:
    f.write(w)
subprocess.run(["pandoc", SUCC, "-o", SUCC[:-3] + ".docx"], check=True)
MP = os.path.join(HERE, "SHA256SUMS_2026-12-14_handcheck_and_withdrawal.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    f.write("%s  %s11_manual_check/validation/%s\n" % (sha(RULED), pre, os.path.basename(RULED)))
    for p in (OUT, SUCC, os.path.abspath(__file__)):
        f.write("%s  %s00_CONTROL/%s\n" % (sha(p), pre, os.path.basename(p)))
print("withdrawal written: %s" % os.path.basename(SUCC))
