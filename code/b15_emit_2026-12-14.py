# -*- coding: utf-8 -*-
"""B15 emission: successor rows for the figures the two buffer rules move, with and without.
Old rows are untouched: a new deliverable gives a new location namespace.
Every value is recomputed here, in this run, from steps.csv, papers.csv and the applied-rules file.
The blind-30 sensitivity numbers are NOT emitted: R038's ruling is unsettled."""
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
OUT = os.path.join(HERE, "results_b15_buffer_rules_2026-12-14.txt")
if os.path.exists(OUT):
    sys.exit("REFUSED: the deliverable exists; a re-run would duplicate rows")

steps = list(csv.DictReader(io.open(STEPS, encoding="utf-8", errors="replace")))
papers = {r["paper_id"]: r for r in csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace"))}
chg = {r["protocol_key"] + "|" + r["slot"]: r
       for r in csv.DictReader(io.open(APPLIED, encoding="utf-8-sig", errors="replace"))}
if len(chg) != 89 or len(steps) != 24697 or len(papers) != 1200:
    sys.exit("REFUSED: inputs are %d changed, %d steps, %d papers" % (len(chg), len(steps), len(papers)))
byproto = collections.defaultdict(list)
for x in steps:
    byproto[x["protocol_key"]].append(x)
bypaper = collections.defaultdict(list)
for pk, rws in byproto.items():
    bypaper[rws[0]["paper_id"]].append(pk)

def outcome(x, after):
    k = x["protocol_key"] + "|" + x["step"]
    return int(chg[k]["outcome_after"]) if (after and k in chg) else int(x["outcome"])
def perstep(step, level, after, fld=None):
    rows = [x for x in steps if x["step"] == step and (fld is None or x["field"] == fld)]
    hit = sum(1 for x in rows if (outcome(x, after) >= 1 if level == "described" else outcome(x, after) == 2))
    return 100.0 * hit / len(rows)
def complete(pk, after, eo):
    rows = [x for x in byproto[pk] if (x["essential"] == "1" if eo else True)]
    return all(outcome(x, after) == 2 for x in rows) if rows else False
def protocol_completeness(after, eo):
    return 100.0 * sum(1 for pk in byproto if complete(pk, after, eo)) / len(byproto)
def paperlevel(after, eo, fld=None, weighted=True):
    num = den = 0.0
    for pid, pks in bypaper.items():
        if fld and papers[pid]["field"] != fld:
            continue
        w = float(papers[pid]["weight"]) if weighted else 1.0
        den += w
        if all(complete(pk, after, eo) for pk in pks):
            num += w
    return 100.0 * num / den

RECIPE = ("per-protocol mean over steps.csv rows of the named step; described is outcome >= 1 and "
          "specified is outcome == 2; the with-rules value substitutes outcome_after from "
          "b15_buffer_rules_applied_2026-12-14b.csv for the 89 rows it names and leaves every other "
          "row at its recorded outcome")
RECIPE_C = ("a protocol counts complete when every step row in scope is outcome == 2; the essential "
            "basis takes only rows with essential == 1, the all-steps basis takes every row; the "
            "paper-level figure counts a paper when all of its protocols are complete, balanced by "
            "the paper weight in papers.csv; the with-rules value substitutes outcome_after from "
            "b15_buffer_rules_applied_2026-12-14b.csv for the 89 rows it names")

vals, lines = [], []
for step, level in (("permeabilization", "described"), ("permeabilization", "specified"),
                    ("blocking", "described"), ("blocking", "specified")):
    for fld in (None, "cancer", "immunology", "neuroscience"):
        for after, tag in ((False, "without"), (True, "with")):
            v = perstep(step, level, after, fld)
            loc = "b15:%s_%s_%s_%s" % (step, level, fld or "all", tag)
            vals.append((v, loc, STEPS, "step == %s, field %s, %s rules" % (step, fld or "all", tag), RECIPE))
for eo, eol in ((True, "essential"), (False, "allsteps")):
    for after, tag in ((False, "without"), (True, "with")):
        vals.append((protocol_completeness(after, eo),
                     "b15:protocol_completeness_%s_%s" % (eol, tag), STEPS,
                     "protocols complete on the %s basis, %s rules" % (eol, tag), RECIPE_C))
    for wt, wl in ((True, "balanced"), (False, "unweighted")):
        for after, tag in ((False, "without"), (True, "with")):
            vals.append((paperlevel(after, eo, None, wt),
                         "b15:all_protocols_complete_%s_%s_%s" % (eol, wl, tag), PAPERS,
                         "papers with every protocol complete, %s basis, %s, %s rules" % (eol, wl, tag),
                         RECIPE_C))
    for fld in ("cancer", "immunology", "neuroscience"):
        for after, tag in ((False, "without"), (True, "with")):
            vals.append((paperlevel(after, eo, fld, True),
                         "b15:all_protocols_complete_%s_%s_%s" % (eol, fld, tag), PAPERS,
                         "papers with every protocol complete, %s basis, balanced, %s, %s rules"
                         % (eol, fld, tag), RECIPE_C))

lines.append("# B15, the two buffer rules: the figures they move, without and with")
lines.append("")
lines.append("Successor to the rows these figures already have elsewhere in the register; those rows")
lines.append("are untouched. Produced by b15_emit_2026-12-14.py. The blind-30 sensitivity numbers are")
lines.append("deliberately absent: R038's ruling is unsettled.")
lines.append("")
for v, loc, src, sel, _ in vals:
    lines.append("%-66s %7.1f" % (loc, v))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

REG.set_deliverable(OUT)
n = 0
for v, loc, src, sel, recipe in vals:
    REG.emit(v, loc, source_file=src, selector=sel, transform="round 1 percent", source_recipe=recipe)
    n += 1
print("emitted %d successor rows into the register" % n)
print("deliverable %s sha256 %s" % (os.path.basename(OUT), sha(OUT)[:20]))
MP = os.path.join(HERE, "SHA256SUMS_2026-12-14_B15_emission.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/00_CONTROL/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    f.write("%s  %s%s\n" % (sha(OUT), pre, os.path.basename(OUT)))
    f.write("%s  %s%s\n" % (sha(os.path.abspath(__file__)), pre, os.path.basename(__file__)))
