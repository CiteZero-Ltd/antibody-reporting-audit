# -*- coding: utf-8 -*-
"""Replay the 32 antibody-level interval ends from raw data (A-0168 item 4).

The re-read session is holding 32 antibody-level ends because it cannot replay them without knowing
the per-paper statistic the builder resamples. A-0168 item 4 asks the main session to state it. This
script states it by reproducing the ends from the raw antibody rows, with no reference to the
builder's own reduction: if the statistic were anything else, the ends would not come out.

The statistic, for both antibody-level quantities, is per PAPER over that paper's PRIMARY antibodies:

    pooled          (k, n)        k meeting the predicate, n primaries in the paper
    per-paper mean  (k/n, 1.0)    a paper with no primaries contributes (0, 0), not a zero

The two distribution rows of each quantity (the share of papers at 0 and at 100 percent) are a
different statistic and are not replayed here; they are the rows whose own selector records that
they cannot be rebuilt from the share.

The estimate is 100 * sum(w*num) / sum(w*den) over the papers in the draw, w the paper weight;
balanced is the mean of the three field estimates. The resampling is the recipe already in the
register: random.Random(20261204), strata visited in sorted order, random.Random.choice over that
stratum's own paper list once per member, papers in stats_pack papers.csv order.

Distinct values of every column used as a factor or threshold are printed before anything is
measured (A-0146 item 6). Nothing is written. No number here is typed.
"""
import csv, io, os, random, collections

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
VAL = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation")
PAPERS = os.path.join(VAL, "stats_pack_2026-12-06", "papers.csv")
ABS = os.path.join(VAL, "stats_pack_2026-12-07", "antibodies.csv")
CI = os.path.join(VAL, "scoring", "paper_weighted_measures_ci_2026-12-04.csv")
FIELDS = ("cancer", "immunology", "neuroscience")
SEED, REPS = 20261204, 2000
YES = {"1", "1.0", "True", "true", "yes"}

papers = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
abs_rows = list(csv.DictReader(io.open(ABS, encoding="utf-8")))
print("papers.csv: %d rows; antibodies.csv: %d rows" % (len(papers), len(abs_rows)))
print("")
print("distinct values of every column used below as a factor or threshold")
for name, rows, cols in (("antibodies.csv", abs_rows, ("role", "resolving_identifier", "dilution_stated")),
                         ("papers.csv", papers, ("field",))):
    for c in cols:
        cnt = collections.Counter(r[c] for r in rows)
        print("  %-16s %-22s %d distinct: %s" % (name, c, len(cnt),
              ", ".join("%s=%d" % kv for kv in cnt.most_common(6))))
print("  %-16s %-22s %d distinct" % ("papers.csv", "stratum", len({r["stratum"] for r in papers})))
print("")

W = {r["paper_id"]: float(r["weight"]) for r in papers}
field_of = {r["paper_id"]: r["field"] for r in papers}
papers_of = collections.OrderedDict()
for r in papers:                                  # papers.csv order, preserved
    papers_of.setdefault(r["stratum"], []).append(r["paper_id"])

PREDS = {"resolving_identifier": lambda a: a["resolving_identifier"] in YES,
         "stated_dilution_counted": lambda a: a["dilution_stated"] in YES}
kn = {q: collections.defaultdict(lambda: [0, 0]) for q in PREDS}
for a in abs_rows:
    if a["role"] != "primary":
        continue
    for q, pred in PREDS.items():
        kn[q][a["paper_id"]][0] += 1 if pred(a) else 0
        kn[q][a["paper_id"]][1] += 1

stat = {}
for q in PREDS:
    stat[(q, "pooled")] = {p: (float(k), float(n)) for p, (k, n) in kn[q].items()}
    stat[(q, "per-paper mean")] = {p: ((k / n, 1.0) if n else (0.0, 0.0))
                                   for p, (k, n) in kn[q].items()}
print("papers with at least one primary: %d of %d" % (len(kn["resolving_identifier"]), len(papers)))
print("")

def estimate(key, pids, field=None):
    s = stat[key]; num = den = 0.0
    for pid in pids:
        if field and field_of.get(pid) != field:
            continue
        v = s.get(pid)
        if not v:
            continue
        w = W.get(pid, 0.0)
        num += w * v[0]; den += w * v[1]
    return (100 * num / den) if den else None

def balanced(key, pids):
    vals = [estimate(key, pids, f) for f in FIELDS]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None

def value(key, pids, field):
    return balanced(key, pids) if field == "balanced" else estimate(key, pids, field)

ALLP = [r["paper_id"] for r in papers]
ci = {}
for r in csv.DictReader(io.open(CI, encoding="utf-8")):
    if (r["quantity"] in PREDS and r["weighted"] == "yes"
            and r["estimator"] in ("pooled", "per-paper mean")):
        ci[(r["quantity"], r["estimator"], r["field"])] = r

print("point estimates, against the 4 December table")
print("%-26s %-16s %-13s %-11s %-11s %s" % ("quantity", "estimator", "field", "table", "mine", "verdict"))
pt_ok = pt_bad = 0
for (q, est, f), r in sorted(ci.items()):
    mine = value((q, est), ALLP, f)
    if mine is None:
        continue
    ok = round(float(r["value"]), 4) == round(mine, 4)
    pt_ok += ok; pt_bad += (not ok)
    print("%-26s %-16s %-13s %-11.4f %-11.4f %s" % (q, est, f, float(r["value"]), mine,
                                                    "exact" if ok else "DIFFERS"))
print("")
print("point estimates exact: %d of %d" % (pt_ok, pt_ok + pt_bad))
if pt_bad:
    raise SystemExit("REFUSING to replay the ends: the per-paper statistic does not reproduce the "
                     "point estimates, so it is not the builder's")

rng = random.Random(SEED)
strata = sorted(papers_of)
draws = []
for _ in range(REPS):
    rs = []
    for st in strata:
        pool = papers_of[st]
        rs.extend(rng.choice(pool) for _ in pool)
    draws.append(rs)
print("drew %d stratified cluster replicates, seed %d" % (REPS, SEED))
print("")

def pct(xs, q):
    xs = sorted(xs); k = (len(xs) - 1) * q; lo = int(k)
    return xs[lo] if lo + 1 >= len(xs) or k == lo else xs[lo] + (k - lo) * (xs[lo + 1] - xs[lo])

print("interval ends, against the 4 December table")
print("%-26s %-16s %-13s %-10s %-10s %-10s %-10s %s"
      % ("quantity", "estimator", "field", "lo table", "lo mine", "hi table", "hi mine", "worst"))
worst = 0.0; n_ends = 0
for (q, est, f), r in sorted(ci.items()):
    reps = [value((q, est), d, f) for d in draws]
    reps = [x for x in reps if x is not None]
    if not reps:
        continue
    lo, hi = pct(reps, 0.025), pct(reps, 0.975)
    dlo = abs(lo - float(r["ci_low"])); dhi = abs(hi - float(r["ci_high"]))
    worst = max(worst, dlo, dhi); n_ends += 2
    print("%-26s %-16s %-13s %-10.4f %-10.4f %-10.4f %-10.4f %.4f"
          % (q, est, f, float(r["ci_low"]), lo, float(r["ci_high"]), hi, max(dlo, dhi)))
print("")
print("ends replayed: %d; largest difference: %.4f" % (n_ends, worst))
