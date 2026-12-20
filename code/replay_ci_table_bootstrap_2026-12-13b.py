# -*- coding: utf-8 -*-
"""A-0169 item 3: replay the eight steps_described interval ends, so recipe 3 can state a fact.

Recipe 3 on those eight rows still asserts that the pack carries no described-step numerator and
that the quantity cannot be rebuilt at all. That was true of `protocols.csv`, which carries
`n_steps_specified` and no described counterpart, and it is false of the pack as a whole: the
re-read session found `steps.csv`, 24,697 rows, one per protocol step, and withdrew the claim.

This replays the ends rather than relaying the re-read session's replay (A-0091). The numerator is
`outcome >= 1` over every step row of a protocol, the per-paper sufficient statistic is the pair
(sum of the per-protocol fractions, number of protocols) - the same reduction the builder's own
comment gives for the per-protocol mean - and the draw is the recipe already in the register:
random.Random(seed), strata in sorted order, random.Random.choice over that stratum's own paper list
once per member, papers in stats_pack_2026-12-06/papers.csv order.

The four point estimates are checked FIRST and the script refuses to replay the ends if any differs,
because an end replayed from a statistic that does not reproduce the point estimate proves nothing.
Distinct values of every column used as a factor or threshold are printed first (A-0146 item 6).
Nothing is written. No number here is typed.
"""
import collections, csv, io, os, random

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
VAL = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation")
PAPERS = os.path.join(VAL, "stats_pack_2026-12-06", "papers.csv")
STEPS = os.path.join(VAL, "stats_pack_2026-12-07", "steps.csv")
TABLE = os.path.join(VAL, "scoring", "paper_weighted_measures_ci_2026-12-04.csv")
FIELDS = ("cancer", "immunology", "neuroscience")
SEED, REPS = 20261204, 2000

P = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
SR = list(csv.DictReader(io.open(STEPS, encoding="utf-8")))
print("papers.csv %d rows; steps.csv %d rows" % (len(P), len(SR)))
print("A-0146 item 6: the columns this replay uses as a factor or threshold")
for name, rows, col in (("steps.csv", SR, "outcome"), ("steps.csv", SR, "field"),
                        ("papers.csv", P, "field")):
    c = collections.Counter(r[col] for r in rows)
    print("   %-11s %-8s %d distinct: %s" % (name, col, len(c),
          ", ".join("%s=%d" % kv for kv in c.most_common(6))))
print("   papers.csv  stratum  %d distinct, all of the form field|cell: %s"
      % (len({r["stratum"] for r in P}), all("|" in r["stratum"] for r in P)))
print("")

W = {r["paper_id"]: float(r["weight"] or 0) for r in P}
field_of = {r["paper_id"]: r["field"] for r in P}
papers_of = collections.OrderedDict()
for r in P:
    papers_of.setdefault(r["stratum"], []).append(r["paper_id"])

byprot = collections.defaultdict(list)
for r in SR:
    byprot[r["protocol_key"]].append(r)
bad = [k for k, v in byprot.items() if len({x["paper_id"] for x in v}) > 1]
print("protocols %d; spanning more than one paper: %d" % (len(byprot), len(bad)))
if bad:
    raise SystemExit("REFUSED: a protocol_key spans several papers; the per-paper reduction would be wrong")

num = collections.defaultdict(float)
den = collections.defaultdict(float)
for k, v in byprot.items():
    pid = v[0]["paper_id"]
    num[pid] += sum(1 for x in v if int(x["outcome"]) >= 1) / float(len(v))
    den[pid] += 1.0
print("papers with at least one protocol: %d" % len(num))
print("")

def est(pids, field=None):
    n = d = 0.0
    for pid in pids:
        if field and field_of.get(pid) != field:
            continue
        if pid not in num:
            continue
        w = W.get(pid, 0.0)
        n += w * num[pid]; d += w * den[pid]
    return (100 * n / d) if d else None

def bal(pids):
    vs = [est(pids, f) for f in FIELDS]
    vs = [v for v in vs if v is not None]
    return sum(vs) / len(vs) if vs else None

def value(pids, field):
    return bal(pids) if field == "balanced" else est(pids, field)

table = {r["field"]: r for r in csv.DictReader(io.open(TABLE, encoding="utf-8"))
         if r["quantity"] == "steps_described" and r["estimator"] == "per-protocol mean"
         and r["definition"] == "inherited" and r["weighted"] == "yes"}
ALL = [r["paper_id"] for r in P]

print("point estimates first; the ends are not replayed unless all four are exact")
print("%-14s %-12s %-12s %s" % ("field", "table", "mine", "verdict"))
bad_pts = 0
for f in FIELDS + ("balanced",):
    t = float(table[f]["value"]); m = value(ALL, f)
    ok = round(t, 4) == round(m, 4)
    bad_pts += (not ok)
    print("%-14s %-12.4f %-12.4f %s" % (f, t, m, "exact" if ok else "DIFFERS"))
print("")
if bad_pts:
    raise SystemExit("REFUSED: %d of 4 point estimates differ, so this is not the builder's "
                     "statistic and its ends would prove nothing" % bad_pts)

rng = random.Random(SEED)
strata = sorted(papers_of)
draws = []
for _ in range(REPS):
    rs = []
    for s in strata:
        pool = papers_of[s]
        rs.extend(rng.choice(pool) for _ in pool)
    draws.append(rs)
print("drew %d stratified cluster replicates, seed %d" % (REPS, SEED))
print("")

def pctl(xs, q):
    xs = sorted(xs); k = (len(xs) - 1) * q; lo = int(k)
    return xs[lo] if lo + 1 >= len(xs) or k == lo else xs[lo] + (k - lo) * (xs[lo + 1] - xs[lo])

print("%-14s %-11s %-11s %-11s %-11s %s" % ("field", "lo table", "lo mine", "hi table", "hi mine", "worst"))
worst = 0.0
for f in FIELDS + ("balanced",):
    reps = [value(d, f) for d in draws]
    lo, hi = pctl(reps, 0.025), pctl(reps, 0.975)
    dlo = abs(lo - float(table[f]["ci_low"])); dhi = abs(hi - float(table[f]["ci_high"]))
    worst = max(worst, dlo, dhi)
    print("%-14s %-11.4f %-11.4f %-11.4f %-11.4f %.6f"
          % (f, float(table[f]["ci_low"]), lo, float(table[f]["ci_high"]), hi, max(dlo, dhi)))
print("")
print("steps_described ends replayed: 8; largest difference: %.6f" % worst)
print("")
print("So the pack does carry a described-step numerator, in steps.csv rather than protocols.csv,")
print("and recipe 3's assertion that the quantity cannot be rebuilt at all is withdrawn.")
