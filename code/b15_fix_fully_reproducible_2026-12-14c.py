# -*- coding: utf-8 -*-
"""Remove the 8 wrong fully_reproducible rows from the B15 b batch and re-emit them correctly.

The b batch computed fully_reproducible over all 1,200 papers. The delivered figure drops the 10
papers whose identification is undefined because they hold no primary, exactly as A-0168 item 4
requires, so the denominator is 1,190. On the 1,190 basis the without-rules values reproduce B12's
delivered 2.5, 5.0, 16.2 and 7.9 exactly; on 1,200 they do not. A wrong row left in the register is
worse than a gap, so the 8 are removed by ONE criterion, their location prefix, and re-emitted here.
The all_protocols_complete rows of the b batch are correct on the 1,200 basis and are not touched."""
import csv, collections, hashlib, importlib.util, io, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = _load("register_lib", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
VAL = os.path.join(os.path.dirname(HERE), "11_manual_check", "validation")
PACK = os.path.join(VAL, "stats_pack_2026-12-07b")
STEPS = os.path.join(PACK, "steps.csv"); PAPERS = os.path.join(PACK, "papers.csv")
APPLIED = os.path.join(VAL, "b15_buffer_rules_applied_2026-12-14b.csv")
OUT = os.path.join(HERE, "results_b15_buffer_rules_2026-12-14c.txt")
REGISTER = REG.REGISTER
BAD = "results_b15_buffer_rules_2026-12-14b.txt:b15sep:fully_reproducible_"
if os.path.exists(OUT):
    sys.exit("REFUSED: the c deliverable exists")

# ---- compute first, and refuse unless the without-rules values reproduce the delivered figures ----
steps = list(csv.DictReader(io.open(STEPS, encoding="utf-8", errors="replace")))
papers = {r["paper_id"]: r for r in csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace"))}
chg = {r["protocol_key"] + "|" + r["slot"]: r
       for r in csv.DictReader(io.open(APPLIED, encoding="utf-8-sig", errors="replace"))}
def passes(s, o, e):
    return o >= 1 if s == "washes" else (o == 2 or (o == 0 and e == "0"))
if sum(1 for x in steps if passes(x["step"], int(x["outcome"]), x["essential"])
       == (x["pass_september"] == "1")) != len(steps):
    sys.exit("REFUSED: September's rule does not reproduce pass_september")
def oc(x, a):
    k = x["protocol_key"] + "|" + x["step"]
    return int(chg[k]["outcome_after"]) if (a and k in chg) else int(x["outcome"])
byproto = collections.defaultdict(list)
for x in steps:
    byproto[x["protocol_key"]].append(x)
bypaper = collections.defaultdict(list)
for pk, r in byproto.items():
    bypaper[r[0]["paper_id"]].append(pk)
T = lambda v: str(v).strip() in ("1", "1.0", "True", "true")
blank = {p for p in bypaper if str(papers[p]["identifies_every_primary"]).strip() == ""}
if len(blank) != 10:
    sys.exit("REFUSED: %d papers with an undefined identification, expected 10" % len(blank))
def fr(a, fld=None):
    n = d = 0.0
    for pid, pks in bypaper.items():
        if pid in blank or (fld and papers[pid]["field"] != fld):
            continue
        w = float(papers[pid]["weight"]); d += w
        if all(passes(x["step"], oc(x, a), x["essential"]) for pk in pks for x in byproto[pk]) \
                and T(papers[pid]["identifies_every_primary"]):
            n += w
    return 100.0 * n / d
vals = {}
for a, tag in ((False, "without"), (True, "with")):
    per = {f: fr(a, f) for f in ("cancer", "immunology", "neuroscience")}
    per["balanced"] = sum(per.values()) / 3.0
    vals[tag] = per
DELIVERED = {"cancer": "2.5", "immunology": "5.0", "neuroscience": "16.2", "balanced": "7.9"}
for f, want in DELIVERED.items():
    got = "%.1f" % vals["without"][f]
    if got != want:
        sys.exit("REFUSED: without-rules %s is %s, delivered is %s" % (f, got, want))
print("the without-rules values reproduce every delivered figure: %s"
      % {f: "%.1f" % vals["without"][f] for f in DELIVERED})

# ---- remove the 8 wrong rows, by one criterion, with hard refusals ----
rows = REG.rows(REGISTER)
bad = [r for r in rows if r["location"].startswith(BAD)]
if len(bad) != 8:
    sys.exit("REFUSED: %d rows match the bad prefix, expected 8" % len(bad))
keep = [r for r in rows if not r["location"].startswith(BAD)]
if len(keep) != len(rows) - 8:
    sys.exit("REFUSED: removal arithmetic does not close")
with GUARD.open_for_write(REGISTER, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, REG.COLS, lineterminator="\n"); w.writeheader(); w.writerows(keep)
print("removed %d wrong rows; the register now holds %d" % (len(bad), len(keep)))

RECIPE = ("September's completeness rule, proved on all 24,697 rows of steps.csv before use (washes "
          "pass at outcome >= 1; every other step passes at outcome == 2, or at outcome == 0 when "
          "not essential), AND identifies_every_primary in papers.csv. The denominator is the 1,190 "
          "papers whose identification is defined: the 10 holding no primary drop out rather than "
          "counting as zeroes, per A-0168 item 4. Field figures are weighted by the paper weight; "
          "the balanced figure is the mean of the three fields. Verified before emission by "
          "reproducing the delivered 2.5, 5.0, 16.2 and 7.9 exactly. The with-rules value "
          "substitutes outcome_after from b15_buffer_rules_applied_2026-12-14b.csv for the 89 rows "
          "it names")
L = ["# B15, fully_reproducible on the September basis, corrected to the 1,190-paper denominator", "",
     "Supersedes the 8 fully_reproducible rows of results_b15_buffer_rules_2026-12-14b.txt, which",
     "used 1,200 and did not reproduce the delivered figures. Those 8 rows have been removed from the",
     "register by their location prefix. The b batch's all_protocols_complete rows are correct on the",
     "1,200 basis and are untouched.", ""]
emit = []
for tag in ("without", "with"):
    for f in ("cancer", "immunology", "neuroscience", "balanced"):
        loc = "b15sep:fully_reproducible_september_%s_%s" % (f, tag)
        L.append("%-62s %10.4f" % (loc, vals[tag][f]))
        emit.append((vals[tag][f], loc, "fully_reproducible_september, %s, %s rules" % (f, tag)))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
REG.set_deliverable(OUT)
for v, loc, sel in emit:
    REG.emit(v, loc, source_file=PAPERS, selector=sel, transform="round 1 percent", source_recipe=RECIPE)
print("emitted %d corrected rows; register now %d" % (len(emit), len(REG.rows(REGISTER))))
MP = os.path.join(HERE, "SHA256SUMS_2026-12-14_B15_emission_c.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/00_CONTROL/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    f.write("%s  %s%s\n" % (sha(OUT), pre, os.path.basename(OUT)))
    f.write("%s  %s%s\n" % (sha(os.path.abspath(__file__)), pre, os.path.basename(__file__)))
print("%s sha256 %s" % (os.path.basename(OUT), sha(OUT)[:20]))
