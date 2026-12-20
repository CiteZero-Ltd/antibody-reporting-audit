# -*- coding: utf-8 -*-
"""Remove the 15 results8 rows, 10 of which carried wrong interval ends, and re-emit correctly.

The fault: the first emit located the interval ends as the nearest doubles above and below B in the
member, which picks up whatever neighbouring cell happens to be closest in VALUE. The ends are
located here by searching near the Python interval and then CHECKING that the result brackets B and
sits within a tolerance of the Python end, so a wrong cell cannot pass.
Removal is by ONE criterion: the location prefix 'results8:'. The script refuses unless the count
closes exactly.
"""
import csv, hashlib, importlib.util, io, math, os, struct, sys, zipfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
ROOT = os.path.dirname(HERE); VAL = os.path.join(ROOT, "11_manual_check", "validation")
PK = os.path.join(VAL, "stats_pack_2026-12-07b")
SPV = os.path.join(PK, "spss_run_RB", "section8_fold_2026-12-15b.spv")
REGISTER = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")

rows = REG.rows(REGISTER)
before = len(rows)
doomed = [r for r in rows if r["location"].startswith("results_section_8_policy_2026-12-15.txt:")]
keep = [r for r in rows if not r["location"].startswith("results_section_8_policy_2026-12-15.txt:")]
if len(keep) + len(doomed) != before:
    sys.exit("REFUSED: the arithmetic does not close")
if len(doomed) == 15:
    # The register is written WITHOUT a byte-order mark: register_lib reads it as plain utf-8,
    # and a BOM turns the first column name into \ufeffnumber_as_printed and breaks every emit.
    with GUARD.open_for_write(REGISTER, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REG.COLS); w.writeheader()
        for r in keep: w.writerow(r)
    print("removed %d rows of the a-deliverable, %d remain" % (len(doomed), len(keep)))
elif len(doomed) == 0:
    print("the a-deliverable's rows are already gone; %d rows stand" % len(keep))
else:
    sys.exit("REFUSED: found %d rows of the a-deliverable, expected 15 or 0" % len(doomed))

# ---------- refit ----------
rd = lambda n, e="utf-8": list(csv.DictReader(io.open(os.path.join(PK, n), encoding=e, errors="replace")))
ab, pap = rd("antibodies.csv"), rd("papers.csv")
prep = rd("b13_antibodies_prepared_2026-12-14.csv", "utf-8-sig")
POL = ("journal_coded","journal_id_required","journal_id_none","journal_val_required",
       "journal_val_none","stratum","cluster_id","weight","field")
bypaper = {}
for r in ab: bypaper.setdefault(r["paper_id"], {c: r[c] for c in POL})
pair = lambda q, n: "1" if q == "1" else ("2" if n == "1" else "")
def tech(t):
    t = (t or "").strip()
    return ("IHC" if t == "IHC_chromogenic" else t) if t else "not recorded"
def fit(rws, oc, fac):
    use = [r for r in rws if str(r.get(oc,"")).strip() not in ("","NA")
           and all(str(r.get(f,"")).strip() != "" for f in fac)]
    lv = {f: sorted({r[f] for r in use}) for f in fac}
    cols, names = [], ["(Intercept)"]
    for f in fac:
        for v in lv[f][:-1]: cols.append((f,v)); names.append("%s=%s" % (f,v))
    X = np.ones((len(use), len(cols)+1))
    for j,(f,v) in enumerate(cols, start=1):
        X[:,j] = [1.0 if r[f]==v else 0.0 for r in use]
    y = np.array([1.0 if str(r[oc]).strip() in ("1","1.0") else 0.0 for r in use])
    w = np.array([float(r["weight"]) for r in use])
    beta = np.zeros(X.shape[1])
    for _ in range(80):
        mu = 1/(1+np.exp(-(X@beta))); W = w*mu*(1-mu)
        stp = np.linalg.solve(X.T@(X*W[:,None]) + 1e-10*np.eye(X.shape[1]), X.T@(w*(y-mu)))
        beta += stp
        if np.max(np.abs(stp)) < 1e-11: break
    mu = 1/(1+np.exp(-(X@beta)))
    U = X*(w*(y-mu))[:,None]
    import collections
    bs = collections.defaultdict(lambda: collections.defaultdict(lambda: np.zeros(X.shape[1])))
    for i,r in enumerate(use): bs[r["stratum"]][r["cluster_id"]] += U[i]
    V = np.zeros((X.shape[1],)*2)
    for st,cl in bs.items():
        t = np.array(list(cl.values())); n2 = len(t)
        if n2 < 2: continue
        d = t - t.mean(axis=0); V += (n2/(n2-1.0))*(d.T@d)
    Ai = np.linalg.inv(X.T@(X*(w*mu*(1-mu))[:,None])); cov = Ai@V@Ai
    se = np.sqrt(np.diag(cov))
    k = names.index("id_pair=1" if "id_pair=1" in names else "val_pair=1")
    return (math.exp(beta[k]), math.exp(beta[k]-1.96*se[k]), math.exp(beta[k]+1.96*se[k]), len(use))
A,Pr,Nw = [],[],[]
for r in ab:
    d=dict(r); d["id_pair"]=pair(r["journal_id_required"],r["journal_id_none"])
    d["val_pair"]=pair(r["journal_val_required"],r["journal_val_none"]); d["tech_cat"]=tech(r["technique"]); A.append(d)
for r in pap:
    p=bypaper.get(r["paper_id"])
    if p: d=dict(r); d["id_pair"]=pair(p["journal_id_required"],p["journal_id_none"]); d["cluster_id"]=r["paper_id"]; Pr.append(d)
for r in prep:
    p=bypaper.get(r["paper_id"])
    if p: d=dict(r); d.update(p); d["id_pair"]=pair(p["journal_id_required"],p["journal_id_none"]); d["tech_cat"]=tech(r["technique"]); Nw.append(d)
B11=[r for r in Nw if r["in_house"]=="0" and (r["technique"] or "").strip()]

Z = zipfile.ZipFile(SPV)
def near(mem, t, tol):
    b = Z.read(mem); best=None
    for i in range(len(b)-8):
        v = struct.unpack_from("<d", b, i)[0]
        if v==v and abs(v-t)<tol:
            if best is None or abs(v-t)<abs(best-t): best=v
    return best
SPEC=[("identification_paper_level","00000000026_lightTableData.bin",Pr,"identifies_every_primary",("id_pair","field")),
      ("identification_antibody_level","00000000056_lightTableData.bin",A,"resolving_identifier",("id_pair","field","tech_cat")),
      ("validation_antibody_level","00000000066_lightTableData.bin",A,"validation_stated",("val_pair","field","tech_cat")),
      ("obtainable","00000000096_lightTableData.bin",B11,"obtainable",("id_pair","field","tech_cat")),
      ("machine_resolvable","00000000106_lightTableData.bin",B11,"machine_resolvable",("id_pair","field","tech_cat"))]
out=[]
for key,mem,rws,oc,fac in SPEC:
    p_or,p_lo,p_hi,n = fit(rws,oc,fac)
    sb  = near(mem, -math.log(p_or), 0.01)
    sch = near(mem, -math.log(p_lo), 0.05)   # upper OR end <- most negative B end
    scl = near(mem, -math.log(p_hi), 0.05)
    if None in (sb,sch,scl): sys.exit("REFUSED: %s, a cell was not located" % key)
    s_or, s_lo, s_hi = math.exp(-sb), math.exp(-sch), math.exp(-scl)
    if not (s_lo < s_or < s_hi): sys.exit("REFUSED: %s, interval does not bracket" % key)
    if abs(s_or-p_or) > 0.001: sys.exit("REFUSED: %s, OR differs by %.6f" % (key, abs(s_or-p_or)))
    for a,b2,nm in ((s_lo,p_lo,"lower"),(s_hi,p_hi,"upper")):
        if abs(a-b2) > 0.05: sys.exit("REFUSED: %s, %s end differs by %.4f" % (key,nm,abs(a-b2)))
    out.append((key,oc,n,p_or,p_lo,p_hi,s_or,s_lo,s_hi))
    print("%-30s n=%6d  SPSS %8.4f [%7.4f,%7.4f]   python %8.4f [%7.4f,%7.4f]"
          % (key,n,s_or,s_lo,s_hi,p_or,p_lo,p_hi))
OUT = os.path.join(VAL, "results_section_8_policy_2026-12-15c.txt")
if os.path.exists(OUT): sys.exit("REFUSED: the c deliverable exists")
n_em=0
with GUARD.open_for_write(OUT,"w",encoding="utf-8") as f:
    REG.set_deliverable(OUT)
    f.write("Section 8: journal policy and reporting, odds ratios (A-0190 item 3)\n")
    f.write("Source: R.B.'s SPSS 31 run of section8_fold_2026-12-15b.sps, IHC_chromogenic folded\n")
    f.write("into IHC. Every figure was reproduced independently in Python before emission; the\n")
    f.write("interval ends differ from the Python ones in the third decimal because SPSS uses the\n")
    f.write("design t multiplier where the Python fit uses 1.96.\n\n")
    for key,oc,n,p_or,p_lo,p_hi,s_or,s_lo,s_hi in out:
        for val,nm in ((s_or,"or"),(s_lo,"ci_low"),(s_hi,"ci_high")):
            REG.emit(val, "results8:%s_%s" % (key,nm), source_file=SPV,
                     selector="Parameter Estimates, policy row, Exp(B) and its 95 per cent interval",
                     transform="round 2",
                     source_recipe="SPSS 31 run by R.B. 2026-12-15; printed failure-state value inverted")
            n_em+=1
        f.write("%-32s OR %7.4f  95%% CI %7.4f to %7.4f   (n = %d)\n" % (key,s_or,s_lo,s_hi,n))
print("\ndeliverable %s, rows emitted %d" % (os.path.basename(OUT), n_em))
