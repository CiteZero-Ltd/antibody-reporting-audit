# -*- coding: utf-8 -*-
"""B15 emission, successor b: the SEPTEMBER-basis figures, which are the ones the paper prints.

The first emission covered the essential-step and all-steps bases and found both unchanged. Neither
is the rule the manuscript uses. September's rule, proved here on all 24,697 rows before use, is:
washes pass when outcome >= 1; every other step passes when outcome == 2, or when outcome == 0 AND
the step is not essential. A step mentioned without parameters therefore scores WORSE than a step
never mentioned, for every step but washes. Under that rule B15 does move the headline.
Old rows are untouched; this is a new deliverable and a new location namespace."""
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
OUT = os.path.join(HERE, "results_b15_buffer_rules_2026-12-14b.txt")
if os.path.exists(OUT):
    sys.exit("REFUSED: the successor deliverable exists")

steps = list(csv.DictReader(io.open(STEPS, encoding="utf-8", errors="replace")))
papers = {r["paper_id"]: r for r in csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace"))}
chg = {r["protocol_key"] + "|" + r["slot"]: r
       for r in csv.DictReader(io.open(APPLIED, encoding="utf-8-sig", errors="replace"))}

def passes(step, outcome, essential):
    if step == "washes":
        return outcome >= 1
    return outcome == 2 or (outcome == 0 and essential == "0")

proved = sum(1 for x in steps
             if passes(x["step"], int(x["outcome"]), x["essential"]) == (x["pass_september"] == "1"))
if proved != len(steps):
    sys.exit("REFUSED: September's rule reproduces only %d of %d rows" % (proved, len(steps)))
print("September's rule proved on all %d rows" % proved)

def oc(x, a):
    k = x["protocol_key"] + "|" + x["step"]
    return int(chg[k]["outcome_after"]) if (a and k in chg) else int(x["outcome"])
byproto = collections.defaultdict(list)
for x in steps:
    byproto[x["protocol_key"]].append(x)
bypaper = collections.defaultdict(list)
for pk, r in byproto.items():
    bypaper[r[0]["paper_id"]].append(pk)
def pcomplete(pk, a):
    return all(passes(x["step"], oc(x, a), x["essential"]) for x in byproto[pk])

IDCOL = "identifies_every_primary"
if IDCOL not in list(papers.values())[0]:
    cand = [c for c in list(papers.values())[0] if "identif" in c]
    sys.exit("REFUSED: no %s column; candidates %s" % (IDCOL, cand))
def ident(pid):
    return str(papers[pid].get(IDCOL, "")).strip() in ("1", "1.0", "True", "true")

def fig(a, fld=None, composite=False):
    n = d = 0.0
    for pid, pks in bypaper.items():
        if fld and papers[pid]["field"] != fld:
            continue
        w = float(papers[pid]["weight"]); d += w
        done = all(pcomplete(pk, a) for pk in pks)
        if composite:
            done = done and ident(pid)
        if done:
            n += w
    return 100.0 * n / d

flips = collections.Counter()
for x in steps:
    k = x["protocol_key"] + "|" + x["step"]
    if k in chg:
        b = passes(x["step"], oc(x, False), x["essential"])
        a = passes(x["step"], oc(x, True), x["essential"])
        if b != a:
            flips["%s %s" % (x["step"], "fail to pass" if a else "PASS TO FAIL")] += 1
print("flips among the 89: %s" % dict(flips))

RECIPE = ("September's completeness rule, proved on all 24,697 rows of steps.csv before use: washes "
          "pass at outcome >= 1; every other step passes at outcome == 2, or at outcome == 0 when "
          "the step is not essential. A paper counts when all of its protocols pass. Field figures "
          "are weighted by the paper weight in papers.csv; the balanced figure is the arithmetic "
          "mean of the three field figures, which is what reproduces the delivered 13.4. The "
          "with-rules value substitutes outcome_after from b15_buffer_rules_applied_2026-12-14b.csv "
          "for the 89 rows it names")
RECIPE_FR = RECIPE + ", and the composite additionally requires " + IDCOL + " in papers.csv"

vals = []
for composite, name in ((False, "all_protocols_complete_september"),
                        (True, "fully_reproducible_september")):
    for a, tag in ((False, "without"), (True, "with")):
        per = {}
        for fld in ("cancer", "immunology", "neuroscience"):
            v = fig(a, fld, composite)
            per[fld] = v
            vals.append((v, "b15sep:%s_%s_%s" % (name, fld, tag), PAPERS,
                         "%s, %s, %s rules" % (name, fld, tag),
                         RECIPE_FR if composite else RECIPE))
        vals.append((sum(per.values()) / 3.0, "b15sep:%s_balanced_%s" % (name, tag), PAPERS,
                     "%s, balanced across fields, %s rules" % (name, tag),
                     RECIPE_FR if composite else RECIPE))
for k, v in sorted(flips.items()):
    vals.append((v, "b15sep:flips_%s" % k.replace(" ", "_").lower(), APPLIED,
                 "step rows whose September pass flag flips, %s" % k, "integer count of rows"))

L = ["# B15 on the SEPTEMBER basis: the figures the manuscript prints", "",
     "Successor to results_b15_buffer_rules_2026-12-14.txt, which covered the essential-step and",
     "all-steps bases and found both unchanged. Neither is the rule the manuscript uses.",
     "September's rule is proved on all 24,697 rows in the producing script before any figure is",
     "computed. Old register rows are untouched.", ""]
for v, loc, _s, _sel, _r in vals:
    L.append("%-62s %10.4f" % (loc, v))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")

REG.set_deliverable(OUT)
for v, loc, src, sel, recipe in vals:
    t = "integer" if loc.startswith("b15sep:flips_") else "round 1 percent"
    REG.emit(v, loc, source_file=src, selector=sel, transform=t, source_recipe=recipe)
print("emitted %d successor rows" % len(vals))
print("deliverable %s sha256 %s" % (os.path.basename(OUT), sha(OUT)[:20]))
MP = os.path.join(HERE, "SHA256SUMS_2026-12-14_B15_emission_b.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/00_CONTROL/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    f.write("%s  %s%s\n" % (sha(OUT), pre, os.path.basename(OUT)))
    f.write("%s  %s%s\n" % (sha(os.path.abspath(__file__)), pre, os.path.basename(__file__)))
