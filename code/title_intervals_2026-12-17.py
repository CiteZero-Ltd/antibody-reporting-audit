# -*- coding: utf-8 -*-
"""A-0210 item 2: the two missing intervals, by the same bootstrap as every other interval.

B15 alone: the per-paper indicator is replicated from b15_fix_fully_reproducible_2026-12-14c.py, and
the script refuses unless the without-rules values reproduce the delivered figures, exactly as that
script does. The strata come from September's design file, as build_bootstrap_ci.py takes them.

Pooled: the kit's own computation, estimated without field balancing.

2,000 replicates, seed 20261204, resampled with replacement within each (field, sampling cell) stratum.
"""
import collections, csv, importlib.util, io, os, random
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
V = os.path.join(ROOT, "11_manual_check", "validation")
PAPERS = os.path.join(V, "stats_pack_2026-12-07b", "papers.csv")
STEPS = os.path.join(V, "stats_pack_2026-12-07b", "steps.csv")
APPLIED = os.path.join(V, "b15_buffer_rules_applied_2026-12-14b.csv")
SEPT = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                          "analysis-files-2026-09-29/papers.csv")
OUT = os.path.join(HERE, "results_title_intervals_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/title_intervals_values_2026-12-17.txt")
REPS, SEED, ARMS = 2000, 20261204, ("cancer", "immunology", "neuroscience")

steps = list(csv.DictReader(io.open(STEPS, encoding="utf-8", errors="replace")))
papers = {r["paper_id"]: r for r in csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace"))}
chg = {r["protocol_key"] + "|" + r["slot"]: r
       for r in csv.DictReader(io.open(APPLIED, encoding="utf-8-sig", errors="replace"))}
CELL = {r["paper_id"]: r.get("sampling_cell", "")
        for r in csv.DictReader(io.open(SEPT, encoding="utf-8", errors="replace"))}
def passes(s, o, e):
    return o >= 1 if s == "washes" else (o == 2 or (o == 0 and e == "0"))
def oc(x, a):
    k = x["protocol_key"] + "|" + x["step"]
    return int(chg[k]["outcome_after"]) if (a and k in chg) else int(x["outcome"])
byproto = collections.defaultdict(list)
for x in steps: byproto[x["protocol_key"]].append(x)
bypaper = collections.defaultdict(list)
for pk, r in byproto.items(): bypaper[r[0]["paper_id"]].append(pk)
T = lambda v: str(v).strip() in ("1", "1.0", "True", "true")
blank = {p for p in bypaper if str(papers[p]["identifies_every_primary"]).strip() == ""}
POP = [p for p in bypaper if p not in blank]
flag = {a: {p: (all(passes(x["step"], oc(x, a), x["essential"]) for pk in bypaper[p] for x in byproto[pk])
                and T(papers[p]["identifies_every_primary"])) for p in POP} for a in (False, True)}
W = {p: float(papers[p]["weight"]) for p in POP}
FLD = {p: papers[p]["field"] for p in POP}
strata = collections.defaultdict(list)
for p in POP: strata[(FLD[p], CELL.get(p, ""))].append(p)
io.open(WORK, "w", encoding="utf-8").write(
    "pop %d blank %d strata %d\n" % (len(POP), len(blank), len(strata)))
print("working values: %s" % WORK)
if len(blank) != 10 or len(POP) != 1190:
    raise SystemExit("REFUSED: %d blank and %d in the population, expected 10 and 1190; values in %s"
                     % (len(blank), len(POP), WORK))
def share(a, pids, fld=None):
    n = d = 0.0
    for p in pids:
        if fld and FLD[p] != fld: continue
        w = W[p]; d += w
        if flag[a][p]: n += w
    return (100.0 * n / d) if d else None
def balanced(a, pids):
    v = [share(a, pids, f) for f in ARMS]
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None
DELIVERED = {"cancer": "2.5", "immunology": "5.0", "neuroscience": "16.2", "balanced": "7.9"}
got = {f: "%.1f" % share(False, POP, f) for f in ARMS}
got["balanced"] = "%.1f" % balanced(False, POP)
for f, want in DELIVERED.items():
    if got[f] != want:
        raise SystemExit("REFUSED: without-rules %s is %s, delivered is %s; the replication is not "
                         "faithful and no interval is emitted; values in %s" % (f, got[f], want, WORK))
print("   replication check: without-rules reproduces %s" % got)

rng = random.Random(SEED)
keys = sorted(strata)
draws = [[rng.choice(strata[k]) for k in keys for _ in strata[k]] for _ in range(REPS)]
def pctl(xs, q):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, max(0, int(q * len(xs))))] if xs else None
b15_pt = balanced(True, POP)
b15_reps = [balanced(True, d) for d in draws]
b15_lo, b15_hi = pctl(b15_reps, 0.025), pctl(b15_reps, 0.975)
pool_pt = share(False, POP)
pool_reps = [share(False, d) for d in draws]
pool_lo, pool_hi = pctl(pool_reps, 0.025), pctl(pool_reps, 0.975)
print("\n   B15 alone, balanced : %.2f [%.2f, %.2f]" % (b15_pt, b15_lo, b15_hi))
print("   pooled, not balanced: %.2f [%.2f, %.2f]" % (pool_pt, pool_lo, pool_hi))

REG.set_deliverable(OUT)
recipe = ("the per-paper indicator replicated from b15_fix_fully_reproducible_2026-12-14c.py on the "
          "1,190 basis, with the strata from September's design file; 2,000 replicates, seed 20261204, "
          "resampled with replacement within each of the %d field-by-cell strata. The script refuses "
          "unless the without-rules values reproduce the delivered 2.5 / 5.0 / 16.2 / 7.9." % len(strata))
n = 0
for slug, (pt, lo, hi), sel in (
        ("b15_balanced", (b15_pt, b15_lo, b15_hi),
         "fully reproducible under the September rule with the buffer rules applied, field-balanced"),
        ("pooled_september_computed", (pool_pt, pool_lo, pool_hi),
         "fully reproducible under the September rule, population-weighted over all three fields, not balanced")):
    for suffix, v in (("", pt), ("_ci_low", lo), ("_ci_high", hi)):
        REG.emit(v, "title:%s%s" % (slug, suffix), source_file=PAPERS, selector=sel,
                 transform="round 1 percent", source_recipe=recipe); n += 1
print("emitted %d rows" % n)
doc = ["Title check: the two intervals A-0210 item 2 asked for", "",
       "%-56s %8s %16s" % ("basis", "point", "95% interval"),
       "%-56s %8s %16s" % ("buffer rules (B15) alone, field-balanced",
                           REG.fmt(b15_pt, "round 1 percent"),
                           "[%s, %s]" % (REG.fmt(b15_lo, "round 1"), REG.fmt(b15_hi, "round 1"))),
       "%-56s %8s %16s" % ("pooled, population-weighted, not balanced",
                           REG.fmt(pool_pt, "round 1 percent"),
                           "[%s, %s]" % (REG.fmt(pool_lo, "round 1"), REG.fmt(pool_hi, "round 1"))), "",
       "B15-alone upper bound reaches 10.0 or more: %s" % ("YES" if b15_hi >= 10.0 else "no"),
       "pooled upper bound reaches 10.0 or more: %s" % ("YES" if pool_hi >= 10.0 else "no"), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("written: %s" % os.path.relpath(OUT, SHARE))
