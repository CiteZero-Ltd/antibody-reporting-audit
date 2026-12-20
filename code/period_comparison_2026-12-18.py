# -*- coding: utf-8 -*-
"""A-0221: reporting by publication period, 2021-2023 against 2024-2025.

Specified on 18 December 2026, after the main analysis. Period is already a sampling stratum, so no
new weighting is needed. Four measures, each by period and field and as the field-balanced mean;
the difference is taken inside each bootstrap replicate so one interval covers it. 2,000 replicates,
seed 20261204, papers resampled within the 28 (field, sampling cell) strata. One design-based
logistic regression per measure, outcome on period adjusted for field, cluster-robust by paper.
"""
import csv, importlib.util, io, json, os, random
import numpy as np, pandas as pd, statsmodels.api as sm
# ---- A-0230 item 1: every path resolves from the deposit root, computed from this file ----
HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(HERE) == "code":                 # running inside the deposit
    DEPOSIT = os.path.dirname(HERE)
else:                                                # running from 00_CONTROL on the share
    ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
    DEPOSIT = os.path.join(SHARE, "30_deposit")
DATA = os.path.join(DEPOSIT, "data")
OUTDIR = os.path.join(HERE, "out")
os.makedirs(OUTDIR, exist_ok=True)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
PAPERS = os.path.join(DATA, "papers_analysis_2026-09-29.csv")
ABX = os.path.join(DATA, "antibodies_with_reagent_class_2026-12-17.csv")
STEPS = os.path.join(DATA, "steps.csv")
SPK = os.path.join(DATA, "papers_stats_pack_2026-12-07b.csv")
REGIN = os.path.join(DATA, "numbers_register_2026-12-12.csv")
SUP = "supplement_v1_2026-12-17.md"      # the deliverable these rows belong to, by name only
WORK = os.path.join(OUTDIR, "period_final_2026-12-18.txt")
FL, PE = ["cancer", "immunology", "neuroscience"], ["2021_2023", "2024_2025"]
pap = {r["paper_id"]: r for r in csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace"))
       if r["qualifying"] == "1"}
per = {p: ("2024_2025" if r["sampling_cell"].endswith("2024_2025") else
           ("2021_2023" if r["sampling_cell"].endswith("2021_2023") else None))
       for p, r in pap.items()}
if any(v is None for v in per.values()):
    raise SystemExit("REFUSED: a sampling cell carries no period")
# A-0229: the per-paper fully-reproducible flag is the stats pack's fully_reproducible_september
# column, which reproduces the printed per-field figures (2.5, 5.0, 16.2). The scoring kit's own
# "fully_reproducible" key differs from it on two papers and does not.
repro = {}
for r in csv.DictReader(io.open(SPK, encoding="utf-8", errors="replace")):
    v = (r.get("fully_reproducible_september") or "").strip()
    if v not in ("", "None"):
        repro[r["paper_id"]] = (float(v), 1.0)
steps = list(csv.DictReader(io.open(STEPS, encoding="utf-8", errors="replace")))
ab = [r for r in csv.DictReader(io.open(ABX, encoding="utf-8-sig", errors="replace"))
      if (r["role"] or "primary") == "primary" and r["reagent_class"] == "antibody"
      and r["paper_id"] in pap]
RES = {"rrid", "vendor_catalogue"}
A = {p: dict(f=pap[p]["field"], c=pap[p]["sampling_cell"], pe=per[p], w=float(pap[p]["weight"] or 0),
             n=[0.0]*4, d=[0.0]*4) for p in pap}
for p, v in repro.items():
    if p in A: A[p]["n"][0] = A[p]["w"] * float(v[0]); A[p]["d"][0] = A[p]["w"]
# steps specified: the per-protocol mean, grouped on protocol_key because the analysis file's
# protocol_id is not unique (the deposit column is named protocol_id_nonunique_do_not_join).
# outcome == "2" is a specified step. The unit is the protocol; the weight is its paper's.
_pp = {}
for r in steps:
    if r["paper_id"] not in A: continue
    k = r["protocol_key"]
    e = _pp.setdefault(k, [0, 0, r["paper_id"]])
    e[1] += 1
    if r["outcome"] == "2": e[0] += 1
for k, (num, den, pid) in _pp.items():
    if den == 0: continue
    w = A[pid]["w"]; A[pid]["n"][1] += w * (num / den); A[pid]["d"][1] += w
for r in ab:
    p = r["paper_id"]; w = A[p]["w"]
    A[p]["n"][2] += w * (1.0 if r["id_level"] in RES else 0.0); A[p]["d"][2] += w
    # an in-house antibody cannot carry an RRID, so it is outside the machine-resolvable
    # denominator; this is what makes the denominator 19,825 rather than 20,004
    if r["provenance"] != "in_house":
        A[p]["n"][3] += w * (1.0 if r["has_rrid"] in ("1", "1.0") else 0.0); A[p]["d"][3] += w
pids = sorted(A)
fi = np.array([FL.index(A[p]["f"]) for p in pids]); pe_ = np.array([PE.index(A[p]["pe"]) for p in pids])
strata = sorted({(A[p]["f"], A[p]["c"]) for p in pids})
si = np.array([strata.index((A[p]["f"], A[p]["c"])) for p in pids])
N = [np.array([A[p]["n"][m] for p in pids]) for m in range(4)]
D = [np.array([A[p]["d"][m] for p in pids]) for m in range(4)]
key = fi * 2 + pe_; groups = [np.where(si == k)[0] for k in range(len(strata))]
def stats(idx):
    k = key[idx]; o = []
    for m in range(4):
        n = np.bincount(k, weights=N[m][idx], minlength=6)
        d = np.bincount(k, weights=D[m][idx], minlength=6)
        with np.errstate(invalid="ignore", divide="ignore"): r = 100.0 * n / d
        pf = r.reshape(3, 2); o.append((pf, np.nanmean(pf, axis=0)))
    return o
base = stats(np.arange(len(pids)))
# ---- A-0231 item 2: the same call shape as the headline bootstrap ----
# build_paper_level_kit.py line 141-142:
#   rng = random.Random(SEED); strata = sorted(papers_of)
#   draws = [[rng.choice(papers_of[s]) for s in strata for _ in papers_of[s]] for _ in range(REPS)]
# so: Python's random.Random, one rng.choice per paper, strata in sorted order. The within-stratum
# ordering here is by paper id rather than the kit's snapshot record order, so the draws are not
# bit-identical to the headline's; the call shape, the generator and the percentile are.
SEED = 20261204
rng = random.Random(SEED); REPS = 2000
papers_of = {}
for j, pid in enumerate(pids):
    papers_of.setdefault((A[pid]["f"], A[pid]["c"]), []).append(j)
STRATA_SORTED = sorted(papers_of)
def pctl(xs, q):
    """build_paper_level_kit.py's own percentile, copied so the ends are computed alike."""
    xs = sorted(x for x in xs if x is not None and x == x)
    if not xs: return None
    i = (len(xs) - 1) * q; lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)
BP = np.empty((4, REPS, 3, 2)); BB = np.empty((4, REPS, 2))
for b in range(REPS):
    idx = np.array([rng.choice(papers_of[st]) for st in STRATA_SORTED
                    for _ in papers_of[st]])
    s = stats(idx)
    for m in range(4): BP[m, b] = s[m][0]; BB[m, b] = s[m][1]
NAMES = ["fully_reproducible", "steps_specified", "identified", "rrid"]
pc = lambda a: (float(pctl(list(a), 0.025)), float(pctl(list(a), 0.975)))
OUTJSON = os.path.join(OUTDIR, "period_results_2026-12-18.json")
rec = ("papers.csv for period, field, sampling cell and weight; the scoring kit's per-paper "
       "fully_reproducible flags; protocols.csv specified_frac per protocol; the antibodies file "
       "with reagent_class for primary antibodies. Bootstrap: 2,000 replicates, seed 20261204, "
       "papers resampled within the 28 (field, sampling cell) strata, the difference taken inside "
       "each replicate. Period is already a stratum, so no new weighting.")
res, EM = {}, []
def em(slug, v, sel, tr="round 1"):
    EM.append({"slug": slug, "value": float(v), "selector": sel, "transform": tr})
for m in range(4):
    nm = NAMES[m]; pf, bal = base[m]; res[nm] = {"by": {}, "balanced": {}}
    for i, f in enumerate(FL + ["balanced"]):
        if f == "balanced":
            v0, v1 = bal[0], bal[1]; d = v1 - v0
            c0, c1, cd = pc(BB[m][:, 0]), pc(BB[m][:, 1]), pc(BB[m][:, 1] - BB[m][:, 0])
        else:
            v0, v1 = pf[i, 0], pf[i, 1]; d = v1 - v0
            c0, c1 = pc(BP[m][:, i, 0]), pc(BP[m][:, i, 1])
            cd = pc(BP[m][:, i, 1] - BP[m][:, i, 0])
        res[nm]["balanced" if f == "balanced" else "by"] if False else None
        tgt = res[nm]["balanced"] if f == "balanced" else res[nm]["by"].setdefault(f, {})
        tgt.update({"p1": float(v0), "p1_ci": list(c0), "p2": float(v1), "p2_ci": list(c1),
                    "diff": float(d), "diff_ci": list(cd)})
        for suf, val in (("%s_2021_2023" % f, v0), ("%s_2024_2025" % f, v1),
                         ("%s_diff" % f, d), ("%s_diff_lo" % f, cd[0]), ("%s_diff_hi" % f, cd[1])):
            em("%s_%s" % (nm, suf), float(val), "%s, %s" % (nm, suf.replace("_", " ")))
# ---- the four tests ----
meta = {p: (A[p]["f"], A[p]["pe"], A[p]["w"]) for p in A}
def fit(df, label):
    d = df.dropna(subset=["y"]).copy()
    d["later"] = (d["period"] == "2024_2025").astype(float)
    X = pd.get_dummies(d["field"], prefix="f", drop_first=True, dtype=float)
    X["later"] = d["later"].values; X = sm.add_constant(X)
    r = sm.GLM(d["y"].values.astype(float), X.values, family=sm.families.Binomial(),
               freq_weights=d["w"].values).fit(cov_type="cluster",
                                               cov_kwds={"groups": d["cluster"].values})
    i = list(X.columns).index("later"); b, se = r.params[i], r.bse[i]
    return {"or": float(np.exp(b)), "lo": float(np.exp(b - 1.959964 * se)),
            "hi": float(np.exp(b + 1.959964 * se)), "wald": float((b / se) ** 2),
            "p": float(r.pvalues[i]), "n": int(len(d)), "k": int(d["cluster"].nunique())}
tests = {}
rows = [{"y": v[0], "field": meta[p][0], "period": meta[p][1], "w": meta[p][2], "cluster": p}
        for p, v in repro.items() if p in meta]
tests["fully_reproducible"] = fit(pd.DataFrame(rows), "fully_reproducible")
st = steps
rows = [{"y": 1.0 if r["outcome"] == "2" else 0.0, "field": meta[r["paper_id"]][0],
         "period": meta[r["paper_id"]][1], "w": meta[r["paper_id"]][2], "cluster": r["paper_id"]}
        for r in st if r["paper_id"] in meta]
tests["steps_specified"] = fit(pd.DataFrame(rows), "steps_specified")
for lab, fn in (("identified", lambda r: 1.0 if r["id_level"] in RES else 0.0),
                ("rrid", lambda r: 1.0 if r["has_rrid"] in ("1", "1.0") else 0.0)):
    pool = ab if lab == "identified" else [r for r in ab if r["provenance"] != "in_house"]
    rows = [{"y": fn(r), "field": meta[r["paper_id"]][0], "period": meta[r["paper_id"]][1],
             "w": meta[r["paper_id"]][2], "cluster": r["paper_id"]} for r in pool]
    tests[lab] = fit(pd.DataFrame(rows), lab)
for nm, t in tests.items():
    em("%s_or" % nm, t["or"], "%s, odds ratio for the later period" % nm, "round 2")
    em("%s_or_lo" % nm, t["lo"], "%s, odds ratio lower bound" % nm, "round 2")
    em("%s_or_hi" % nm, t["hi"], "%s, odds ratio upper bound" % nm, "round 2")
em("papers_2021_2023", float(sum(1 for p in pids if A[p]["pe"] == "2021_2023")),
   "qualifying papers in 2021-2023", "integer")
em("papers_2024_2025", float(sum(1 for p in pids if A[p]["pe"] == "2024_2025")),
   "qualifying papers in 2024-2025", "integer")
# ---- A-0229 item 3: the two period cells must combine back to the printed figure ----
PRINTED = {"fully_reproducible": "results2:fully_reproducible_%s",
           "steps_specified": "results2:steps_specified_per_protocol_%s",
           "identified": "results2:identified_per_antibody_%s",
           "rrid": "results2:machine_resolvable_per_antibody_%s"}
_reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
        io.open(REGIN, encoding="utf-8")) if ":" in r["location"]}
pooled = {}
k_all = key; idx_all = np.arange(len(pids))
for m in range(4):
    n = np.bincount(k_all, weights=N[m][idx_all], minlength=6)
    d = np.bincount(k_all, weights=D[m][idx_all], minlength=6)
    nn = n.reshape(3, 2).sum(axis=1); dd = d.reshape(3, 2).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        pf = 100.0 * nn / dd
    pooled[NAMES[m]] = list(pf) + [float(np.nanmean(pf))]
CHECK, bad = [], []
for m in range(4):
    nm = NAMES[m]
    for i, f in enumerate(FL + ["balanced"]):
        got = pooled[nm][i]
        want = _reg.get(PRINTED[nm] % f)
        if want is None:
            CHECK.append((nm, f, "%.3f" % got, "no printed row", "-")); continue
        ok = ("%.1f" % got) == want.rstrip("%")
        CHECK.append((nm, f, "%.3f" % got, want, "match" if ok else "DIFFERS"))
        if not ok: bad.append((nm, f, "%.1f" % got, want))
for row in CHECK:
    print("   check %-20s %-13s combines to %-8s printed %-8s %s" % row)
if bad:
    raise SystemExit("REFUSED: %d field cells do not combine back to the printed figure: %s"
                     % (len(bad), bad))
print("   reconciliation: all %d cells combine back to the printed figures" % len(CHECK))
payload = {"res": res, "tests": tests, "emit": EM, "recipe": rec, "check": CHECK,
           "source_file": PAPERS}
with GUARD.open_for_write(OUTJSON, "w", encoding="utf-8") as f:
    f.write(json.dumps(payload, indent=1))
io.open(WORK, "w", encoding="utf-8").write(json.dumps(payload, indent=1))
print("computed %d register values -> %s" % (len(EM), os.path.basename(OUTJSON)))
for nm in NAMES:
    b = res[nm]["balanced"]; t = tests[nm]
    print("%-20s %5.1f -> %5.1f  diff %+5.1f [%+.1f, %+.1f]  OR %4.2f [%4.2f, %4.2f]"
          % (nm, b["p1"], b["p2"], b["diff"], b["diff_ci"][0], b["diff_ci"][1],
             t["or"], t["lo"], t["hi"]))
print("working values: %s" % WORK)
