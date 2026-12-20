# -*- coding: utf-8 -*-
"""Can the paper-level kit's interval ends be reproduced without publishing the draws?

The re-read session recomputed the 24 bootstrap ends with its own code and landed within 0.37 points,
which is Monte Carlo error between implementations, and asked whether `recomputable = yes` is honest
for such a row. This script tests the other answer: that the draws are replayable from what the row
already names, if the row also names the generator and the two orderings.

The claim under test: the kit's draws are random.Random(20261204) with the strata visited in sorted
order and each stratum's papers in the order they appear in the pack's papers.csv. If that is right,
the ends reproduce to the fourth decimal, and nothing needs publishing beyond three words in the
selector. If it is wrong, the ends will not reproduce and publishing the draws is the answer.

Writes nothing. It is a measurement, and its result decides what to propose.
"""
import collections, csv, io, os, random

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
VAL = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation")
PAPERS = os.path.join(VAL, "stats_pack_2026-12-06", "papers.csv")
KIT = os.path.join(VAL, "scoring", "paper_level_kit_2026-12-07.csv")
SEED, REPS = 20261204, 2000
ARMS = ("cancer", "immunology", "neuroscience")
COL = {"all_protocols_complete": "all_protocols_complete_september",
       "fully_reproducible": "fully_reproducible_september",
       "identifies_every_primary": "identifies_every_primary"}

P = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
print("A-0156 item 6: the columns this replay uses")
print("   rows %d, fields %s" % (len(P), dict(sorted(collections.Counter(r["field"] for r in P).items()))))
print("   stratum: %d distinct, of the form field|cell: %s"
      % (len(set(r["stratum"] for r in P)), all("|" in r["stratum"] for r in P)))
for q, c in sorted(COL.items()):
    print("   %-26s values %s" % (c, dict(sorted(collections.Counter(r[c] for r in P).items()))))
print("")

W = {r["paper_id"]: float(r["weight"] or 0) for r in P}
field_of = {r["paper_id"]: r["field"] for r in P}
papers_of = collections.defaultdict(list)
for r in P:                                  # pack order, which is the ordering under test
    papers_of[r["stratum"]].append(r["paper_id"])
val = {q: {r["paper_id"]: (1.0 if r[c] in ("1", "1.0", "True", "true") else 0.0)
           for r in P if r[c] not in ("", "None")} for q, c in COL.items()}

def est(q, pids, field=None):
    s = val[q]; n = d = 0.0
    for pid in pids:
        if field and field_of[pid] != field:
            continue
        if pid not in s:
            continue
        w = W.get(pid, 0.0); n += w * s[pid]; d += w
    return (100 * n / d) if d else None

def bal(q, pids):
    vs = [est(q, pids, f) for f in ARMS]
    vs = [v for v in vs if v is not None]
    return sum(vs) / len(vs) if vs else None

def pctl(xs, qq):
    xs = sorted(x for x in xs if x is not None)
    i = (len(xs) - 1) * qq
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)

rng = random.Random(SEED)
strata = sorted(papers_of)
draws = [[rng.choice(papers_of[s]) for s in strata for _ in papers_of[s]] for _ in range(REPS)]
print("draws: %d replicates over %d strata, %d clusters each, generator random.Random(%d)"
      % (len(draws), len(strata), len(draws[0]), SEED))
print("")

kit = {(r["quantity"], r["field"]): r for r in csv.DictReader(io.open(KIT, encoding="utf-8"))}
ALLP = sorted(field_of)
print("%-26s %-13s %-22s %-22s %s" % ("quantity", "field", "published interval",
                                      "replayed interval", "largest difference"))
worst = 0.0
rows = 0
for q in sorted(COL):
    reps_all = None
    for f in ARMS + ("balanced",):
        r = kit.get((q, f))
        if not r:
            continue
        reps = [bal(q, d) if f == "balanced" else est(q, d, f) for d in draws]
        lo, hi = round(pctl(reps, 0.025), 4), round(pctl(reps, 0.975), 4)
        plo, phi = float(r["ci_low"]), float(r["ci_high"])
        dmax = max(abs(lo - plo), abs(hi - phi))
        worst = max(worst, dmax); rows += 1
        print("%-26s %-13s %-22s %-22s %.4f" % (q, f, "%.4f - %.4f" % (plo, phi),
                                                "%.4f - %.4f" % (lo, hi), dmax))
print("")
print("rows compared: %d   largest difference on any interval end: %.4f" % (rows, worst))
print("the ordering claim is %s" % ("CONFIRMED: the draws replay from the seed alone"
                                    if worst < 0.00005 else
                                    "NOT confirmed by this ordering; the draws differ"))
