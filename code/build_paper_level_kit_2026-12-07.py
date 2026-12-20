#!/usr/bin/env python3
"""A-0120 item 1: the paper-level all-or-nothing measures on the KIT, with intervals.
A-0120 item 3: the two readings of the per-paper step mean.

Amit's completeness rule of 2026-09-29, reconstructed from scripts/build_pack_0929.py and verified
against the stored flags before any kit figure was computed (base 13.04, washspec 10.11, washfree
17.16, all four values each, 0 disagreements):

    outcome per applicable slot: 2 specified, 1 described but not specified, 0 neither
    washes          base: outcome >= 1 | washspec: outcome == 2 | washfree: slot excluded
    essential step  outcome == 2
    other step      outcome != 1          (silence passes; "named without detail" does not)
    protocol complete = every applicable step passes;  paper = every protocol complete

essential, from build_pack_0929.py: WB {blocking, primary_incubation, detection};
FACS {primary_incubation}; IHC/IF/ICC {fixation, blocking, primary_incubation, detection};
secondary_incubation is essential when a secondary is needed (FACS: the paper has a FACS secondary or
a biotin-conjugated FACS primary; otherwise: any primary for that paper and technique is unconjugated
or biotin); retrieval is essential only for IHC/IF/ICC on ffpe, tissue_microarray or archival_clinical.

Estimator as A-0117 item 2: stratified cluster bootstrap, strata = field x sampling cell, clusters =
papers, 2,000 replicates, seed 20261204.
"""
import json, os, sys, csv, io, copy, importlib.util, random
from collections import defaultdict

SEED = 20261204; REPS = int(os.environ.get("REPS", "2000"))
CORPUS_ROOT   = os.environ.get("CORPUS_ROOT") or os.path.expanduser("~/mnt/startup/manuscript-corpus")
CITEZERO_ROOT = os.environ.get("CITEZERO_ROOT") or os.path.expanduser(
    "~/mnt/Benbenishty Team Folder/CiteZero_Shared")
J = os.path.join
SNAP = J(CORPUS_ROOT, "snapshots", "2026-09-26-final")
PAPERS = J(CORPUS_ROOT, "Claude outputs", "analysis-files-2026-09-29", "papers.csv")
OUT = J(CITEZERO_ROOT, "FROM_RAMI", "11_manual_check", "validation", "scoring")
def load_tree(path, names):
    for n in ("normalize","ingest","target_class","regex_ids","reslice"): sys.modules.pop(n, None)
    sys.path.insert(0, path)
    try:
        o = []
        for n in names:
            s = importlib.util.spec_from_file_location(n, J(path, n + ".py"))
            m = importlib.util.module_from_spec(s); sys.modules[n] = m
            s.loader.exec_module(m); o.append(m)
        return o
    finally: sys.path.pop(0)
NK, ING = load_tree(J(CORPUS_ROOT,"reread_v2","blind13_kit","kit","scripts"), ("normalize","ingest"))
(NS,)   = load_tree(J(CORPUS_ROOT,"scripts"), ("normalize",))
ARMS = ("cancer","immunology","neuroscience"); YES = {True,"yes","Yes","YES","true"}
RESOLVING = {"rrid","vendor_catalogue"}
ESS = {"WB": {"blocking","primary_incubation","detection"}, "FACS": {"primary_incubation"}}
for t in ("IHC","IF","ICC"): ESS[t] = {"fixation","blocking","primary_incubation","detection"}
RETRIEVAL_PREP = {"ffpe","tissue_microarray","archival_clinical"}
SLOTKEY = {"sample.section_um": "section_thickness"}
P = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
W = {r["paper_id"]: float(r["weight"] or 0) for r in P}
CELL = {r["paper_id"]: r.get("sampling_cell","") for r in P}
SEPF = {r["paper_id"]: r for r in P}
pm = lambda r: (r.get("ids") or {}).get("pmcid")

recs_by_arm = {}
for arm in ARMS:
    rs = [json.loads(l) for l in open(J(SNAP, arm, "papers.jsonl"), encoding="utf-8")]
    v = NS.read_domain_verdicts(J(SNAP, arm, "domain_review.csv"))
    rs = [r for r in rs if v.get(((r.get("ids") or {}).get("doi") or "").lower()) != "exclude"]
    recs_by_arm[arm] = [r for r in rs if r.get("uses_antibody") in YES]

stat = defaultdict(dict); papers_of = defaultdict(list); field_of = {}
print("scoring on the kit ...", flush=True)
for arm in ARMS:
    for r in recs_by_arm[arm]:
        d = copy.deepcopy(r); ING.normalise(d); pid = pm(d)
        field_of[pid] = arm; papers_of[(arm, CELL.get(pid,""))].append(pid)
        abs_ = d.get("antibodies") or []
        prim = [a for a in abs_ if NK.reagent_class(a) == "antibody"
                and (a.get("role") or "primary") == "primary"]
        allid = bool(prim) and all(NK.antibody_identification_level(a) in RESOLVING for a in prim)
        # secondary-needed, per Amit's rule
        # ---- A-0136 reading B (regenerated 2026-12-07). See build_two_rules_2026-12-07.py.
        scored_prim=[a for a in prim if a.get("scored") not in (0,"0")]
        _base=lambda v,t: str(v or "")==t or str(v or "").startswith(t+"_")
        def essential(tech,step,prep):
            if step=="secondary_incubation":
                if any(a.get("role")=="secondary" and NK.reagent_class(a)=="antibody"
                       and _base(a.get("app"),tech) for a in abs_):
                    return True
                fam=[a for a in scored_prim if _base(a.get("app"),tech)]
                if not fam: return True
                if tech=="FACS":
                    return any(a.get("conjugate_type")=="biotin" for a in fam)
                return any(a.get("conjugate_type") in (None,"","biotin") for a in fam)
            if step=="retrieval": return tech in ("IHC","IF","ICC") and prep in RETRIEVAL_PREP
            return step in ESS.get(tech,set())
        ok = {"base": True, "washspec": True, "washfree": True}; nprot = 0
        pooled_n = pooled_d = 0; twostage = []
        for a in d.get("applications", []):
            tech = a.get("app")
            prep = ((a.get("sample") or {}).get("prep_type") or {}).get("value")
            desc = NK.derive_coverage(a, abs_, a.get("permeabilization_applicability"))
            spec = NK.derive_coverage_parameterised(a, abs_, a.get("permeabilization_applicability"))
            slots = [k for k, v in spec.items() if v is not None]
            if not slots: continue
            nprot += 1
            for k in slots:
                step = SLOTKEY.get(k, k)
                o = 2 if spec.get(k) is True else (1 if desc.get(k) is True else 0)
                e = essential(tech, step, prep)
                if step == "washes":
                    ok["base"] &= (o >= 1); ok["washspec"] &= (o == 2)
                else:
                    p = (o == 2) if e else (o != 1)
                    for v in ("base","washspec","washfree"): ok[v] &= p
                pooled_d += 1; pooled_n += 1 if spec.get(k) is True else 0
            twostage.append(sum(1 for k in slots if spec.get(k) is True) / len(slots))
        if nprot:
            for v, nm in (("base","all_protocols_complete"),
                          ("washspec","all_protocols_complete_washspec"),
                          ("washfree","all_protocols_complete_washfree")):
                stat[(nm,"per-paper")][pid] = (1.0 if ok[v] else 0.0, 1.0)
            if prim:
                stat[("identifies_every_primary","per-paper")][pid] = (1.0 if allid else 0.0, 1.0)
                for v, nm in (("base","fully_reproducible"),
                              ("washspec","fully_reproducible_washspec"),
                              ("washfree","fully_reproducible_washfree")):
                    stat[(nm,"per-paper")][pid] = (1.0 if (allid and ok[v]) else 0.0, 1.0)
            stat[("steps_specified_two_stage","per-paper")][pid] = (sum(twostage)/len(twostage), 1.0)
            stat[("steps_specified_pooled_within_paper","per-paper")][pid] = (pooled_n/pooled_d, 1.0)
ALLP = sorted(field_of)
print(f"  {len(ALLP)} papers, {len(papers_of)} strata", flush=True)
def est(key, pids, field=None):
    s = stat[key]; n = dd = 0.0
    for pid in pids:
        if field and field_of[pid] != field: continue
        v = s.get(pid)
        if not v: continue
        w = W.get(pid, 0.0); n += w*v[0]; dd += w*v[1]
    return (100*n/dd) if dd else None
def bal(key, pids):
    vs = [est(key, pids, f) for f in ARMS]; vs = [v for v in vs if v is not None]
    return sum(vs)/len(vs) if vs else None
rng = random.Random(SEED); strata = sorted(papers_of)
draws = [[rng.choice(papers_of[s]) for s in strata for _ in papers_of[s]] for _ in range(REPS)]
def pctl(xs, q):
    xs = sorted(x for x in xs if x is not None)
    if not xs: return None
    i = (len(xs)-1)*q; lo, hi = int(i), min(int(i)+1, len(xs)-1)
    return xs[lo] + (xs[hi]-xs[lo])*(i-lo)
SEPCOL = {"all_protocols_complete":"all_protocols_complete",
 "all_protocols_complete_washspec":"all_protocols_complete_washspec",
 "all_protocols_complete_washfree":"all_protocols_complete_washfree",
 "fully_reproducible":"fully_reproducible","fully_reproducible_washspec":"fully_reproducible_washspec",
 "fully_reproducible_washfree":"fully_reproducible_washfree",
 "identifies_every_primary":"all_primaries_identified"}
def sept(col, field=None):
    n = dd = 0.0
    for pid, r in SEPF.items():
        if r["qualifying"] != "1" or pid not in field_of: continue
        if field and r["field"] != field: continue
        x = r.get(col, "")
        if x in ("","None"): continue
        w = float(r["weight"] or 0); dd += w
        if x in ("1","1.0","True","true"): n += w
    return (100*n/dd) if dd else None
out = []
for key in sorted(stat):
    qn, e = key
    for f in ARMS + ("balanced",):
        p = bal(key, ALLP) if f == "balanced" else est(key, ALLP, f)
        if p is None: continue
        reps = [bal(key, r) if f == "balanced" else est(key, r, f) for r in draws]
        sc = SEPCOL.get(qn)
        sv = (sum(sept(sc,a) for a in ARMS)/3 if f == "balanced" else sept(sc,f)) if sc else None
        out.append({"quantity":qn,"field":f,"estimator":e,"definition":"inherited","weighted":"yes",
                    "value":round(p,4),"ci_low":round(pctl(reps,0.025),4),
                    "ci_high":round(pctl(reps,0.975),4),
                    "september_value":(round(sv,4) if sv is not None else ""),
                    "change_vs_september":(round(p-sv,4) if sv is not None else ""),
                    "n_papers":sum(1 for pid in ALLP if pid in stat[key]
                                   and (f=="balanced" or field_of[pid]==f)),
                    "reps":REPS,"seed":SEED,"script":"00_CONTROL/build_paper_level_kit.py"})
dest = J(OUT, "paper_level_kit_2026-12-07.csv")
with io.open(dest,"w",encoding="utf-8",newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
    w.writeheader(); w.writerows(out)
print(f"wrote {len(out)} rows -> {dest}\n")
print(f"{'quantity':36s} {'kit':>7s} {'95% CI':>16s} {'Sept':>7s} {'change':>8s}")
for r in out:
    if r["field"] != "balanced": continue
    print(f"{r['quantity']:36s} {r['value']:7.2f} [{r['ci_low']:6.2f},{r['ci_high']:6.2f}] "
          f"{(r['september_value'] if r['september_value']!='' else '-'):>7} "
          f"{(r['change_vs_september'] if r['change_vs_september']!='' else '-'):>8}")
print("\nflips (papers, unweighted):")
for qn,col in SEPCOL.items():
    k = stat.get((qn,"per-paper"))
    if not k: continue
    up=dn=0
    for pid,v in k.items():
        s = SEPF.get(pid,{}).get(col,"")
        if s in ("","None"): continue
        if (v[0]==1.0) and s not in ("1","1.0","True","true"): up+=1
        elif (v[0]!=1.0) and s in ("1","1.0","True","true"): dn+=1
    print(f"   {qn:36s} kit yes / Sept no: {up:4d}    Sept yes / kit no: {dn:4d}")
