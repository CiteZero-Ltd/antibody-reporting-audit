# -*- coding: utf-8 -*-
"""Can the 48 interval ends taken from paper_weighted_measures_ci_2026-12-04.csv be replayed?

The re-read session's 09:08 reply asks for these ends what it asked for the kit's 24 yesterday: a
recipe a reader can follow. Their hypothesis was that if build_bootstrap_ci.py draws the way
build_paper_level_kit.py draws, it is the same sentence. Reading both confirms the shapes match -
random.Random(20261204), strata visited in sorted order, random.Random.choice over that stratum's own
cluster list once per cluster - but reading is not reproducing, so this script reproduces.

It takes the quantity the pack can support on its own, steps_specified at the per-protocol mean with
inherited evidence, whose per-paper sufficient statistic the builder states in a comment: the sum of
the per-protocol fractions and the number of protocols. It checks the four point estimates first and
only then the eight interval ends, because an end that matches while the point estimate does not would
mean nothing.

What it deliberately does NOT attempt, and why, is printed at the end.
"""
import collections, csv, io, os, random

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
VAL = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation")
PAPERS = os.path.join(VAL, "stats_pack_2026-12-06", "papers.csv")
PROTOS = os.path.join(VAL, "stats_pack_2026-12-06", "protocols.csv")
TABLE = os.path.join(VAL, "scoring", "paper_weighted_measures_ci_2026-12-04.csv")
SEED, REPS = 20261204, 2000
ARMS = ("cancer", "immunology", "neuroscience")

P = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
PR = list(csv.DictReader(io.open(PROTOS, encoding="utf-8")))
print("A-0156 item 6: the columns this replay uses")
print("   papers %d, fields %s" % (len(P), dict(sorted(collections.Counter(r["field"] for r in P).items()))))
print("   strata %d distinct, all of the form field|cell: %s"
      % (len(set(r["stratum"] for r in P)), all("|" in r["stratum"] for r in P)))
print("   protocols %d, with n_steps_applicable > 0: %d"
      % (len(PR), sum(1 for r in PR if float(r["n_steps_applicable"] or 0) > 0)))
print("")

W = {r["paper_id"]: float(r["weight"] or 0) for r in P}
field_of = {r["paper_id"]: r["field"] for r in P}
papers_of = collections.defaultdict(list)
for r in P:
    papers_of[r["stratum"]].append(r["paper_id"])

num = collections.defaultdict(float)
den = collections.defaultdict(float)
for r in PR:
    ap = float(r["n_steps_applicable"] or 0)
    if ap <= 0:
        continue
    num[r["paper_id"]] += float(r["n_steps_specified"] or 0) / ap
    den[r["paper_id"]] += 1.0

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
    vs = [est(pids, f) for f in ARMS]
    vs = [v for v in vs if v is not None]
    return sum(vs) / len(vs) if vs else None

table = {r["field"]: r for r in csv.DictReader(io.open(TABLE, encoding="utf-8"))
         if r["quantity"] == "steps_specified" and r["estimator"] == "per-protocol mean"
         and r["definition"] == "inherited"}
ALLP = sorted(field_of)

print("the point estimates first: an end that matched while these did not would mean nothing")
bad = []
for f in ARMS + ("balanced",):
    got = bal(ALLP) if f == "balanced" else est(ALLP, f)
    want = float(table[f]["value"])
    ok = abs(got - want) < 0.00005
    if not ok:
        bad.append(f)
    print("   %-13s replayed %.4f   table %.4f   %s" % (f, got, want, "match" if ok else "DIFFERS"))
if bad:
    raise SystemExit("REFUSED: %d point estimates differ, so the reconstruction is not the builder's. "
                     "No claim made about the ends." % len(bad))
print("   all four reproduce exactly")
print("")

rng = random.Random(SEED)
strata = sorted(papers_of)
draws = []
for _ in range(REPS):
    rs = []
    for st in strata:
        pool = papers_of[st]
        rs.extend(rng.choice(pool) for _ in pool)
    draws.append(rs)
print("draws: %d replicates over %d strata, %d clusters each, random.Random(%d).choice per cluster"
      % (len(draws), len(strata), len(draws[0]), SEED))

def pctl(xs, q):
    xs = sorted(x for x in xs if x is not None)
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)

print("")
print("%-13s %-23s %-23s %s" % ("field", "published interval", "replayed interval", "largest diff"))
worst = 0.0
for f in ARMS + ("balanced",):
    reps = [bal(d) if f == "balanced" else est(d, f) for d in draws]
    lo, hi = round(pctl(reps, 0.025), 4), round(pctl(reps, 0.975), 4)
    plo, phi = float(table[f]["ci_low"]), float(table[f]["ci_high"])
    dmax = max(abs(lo - plo), abs(hi - phi))
    worst = max(worst, dmax)
    print("%-13s %-23s %-23s %.4f" % (f, "%.4f - %.4f" % (plo, phi), "%.4f - %.4f" % (lo, hi), dmax))
print("")
print("largest difference on any end: %.4f" % worst)
print("the recipe is %s for this table"
      % ("CONFIRMED: the same sentence as the kit's" if worst < 0.00005 else "NOT confirmed"))
print("")
print("not attempted here, and why:")
print("   steps_described    the pack has no described-step numerator: n_steps_scored equals")
print("      n_steps_applicable in every protocol row, which the re-read session also found, so the")
print("      quantity cannot be rebuilt from the share at all, with or without a recipe.")
print("   resolving_identifier and stated_dilution_counted   antibodies.csv can support them, but")
print("      the builder's own per-paper statistic for the pooled and per-paper-mean estimators is")
print("      not stated in a comment the way the per-protocol one is, and guessing it would be the")
print("      reimplementation mistake this project has already paid for four times. Next.")
