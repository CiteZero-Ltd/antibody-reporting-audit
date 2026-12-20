#!/usr/bin/env python3
"""Recompute the manuscript's results for all three arms from one frozen snapshot.

2026-09-26. Reads `snapshots/<name>/{cancer,immunology,neuroscience}/papers.jsonl` and the
draw files, and writes one JSON of every estimate plus CSV tables. Nothing in the corpora
is modified: every derivation below happens in memory.

What it does that the per-arm `analyse.py` does not:

1. **One unit in all three arms.** The neuroscience corpus still holds its extra protocols
   nested inside `applications[].variants`; the other two arms had them materialised by
   `split_variants.py`. Here neuroscience is materialised in memory with the same function,
   and coverage for the new records is derived with the same `normalize` functions.

2. **Inherited slots recovered.** `split_variants.py` is not idempotent: re-running it on an
   already-split corpus rewrites every record as a first-described protocol with no
   inherited slots. It was re-run after every later wave, so the `inherited_slots` markers
   in cancer and immunology are gone. A materialised variant is still recognisable (it
   carries `variant_note` or `inherits_base`, which a base record never does), and the
   slots it inherited are exactly those deep-equal to its base record's slot (materialise
   copies them). This is checked against the 36 immunology records whose markers survived.

3. **Sampling weights, the same estimator in all three arms.** Per stratum-window cell h:
   N_h eligible in the frame, n_h papers drawn in the fully resolved draw, q_h of them
   qualifying. The cell's qualifying population is Q_h = N_h q_h / n_h, and every
   qualifying paper read in the cell (including top-up papers) carries Q_h / (qualifying
   read in h). For neuroscience the resolved draw is screen positions 1-930 and this
   reduces to N_h / n_h.

4. **Confidence intervals** from a stratified cluster bootstrap over papers (records within
   a paper move together), 2,000 replicates, percentile intervals.

5. **MDAR over qualifying papers only.** Negatives are dropped from every MDAR denominator.
"""
import os, sys, json, csv, copy, random, collections, math

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import normalize as N  # noqa: E402

SNAP = os.environ.get("SNAP", os.path.join(ROOT, "snapshots", "2026-09-26-final"))
OUT = os.environ.get("OUT", os.path.join(ROOT, "Claude outputs", "results-2026-09-26"))
REPS = int(os.environ.get("REPS", "2000"))
os.makedirs(OUT, exist_ok=True)

SLOTS = ["sample", "fixation", "retrieval", "permeabilization", "blocking",
         "primary_incubation", "secondary_incubation", "washes", "detection",
         "peroxidase_quench", "biotin_block", "autofluorescence_quench",
         "companion_stains", "outsourced", "facs_purpose",
         "permeabilization_applicability", "target_localisation"]
COV_OF = {"sample": "sample.section_um"}          # slot name -> coverage key
APPS = ["WB", "IHC", "IF", "ICC", "FACS"]


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def csv_rows(p):
    return list(csv.DictReader(l for l in open(p, encoding="utf-8") if not l.startswith("#")))


def pmcid(r):
    return (r.get("ids") or {}).get("pmcid")


def qualifying(r):
    return bool(r.get("applications"))


# --------------------------------------------------------------------- units
def strip(v):
    if isinstance(v, dict):
        return {k: strip(x) for k, x in v.items() if k not in ("evidence_inherited", "evidence_recovered")}
    if isinstance(v, list):
        return [strip(x) for x in v]
    return v


def derive(a, r):
    perm = a.get("permeabilization_applicability")
    a["coverage"] = N.derive_coverage(a, r.get("antibodies"), perm)
    a["coverage_parameterised"] = N.derive_coverage_parameterised(a, r.get("antibodies"), perm)


def materialise(app):
    """split_variants.materialise, verbatim in effect."""
    variants = app.get("variants") or []
    base = {k: v for k, v in app.items() if k != "variants"}
    base["protocol_index"] = 0
    base["inherited_slots"] = []
    base["_variant"] = False
    out = [base]
    for i, v in enumerate(variants, 1):
        if not isinstance(v, dict):
            continue
        rec = copy.deepcopy(base)
        own = [k for k in SLOTS if k in v and v.get(k) not in (None, [], {})]
        for k in own:
            rec[k] = copy.deepcopy(v[k])
        rec["protocol_index"] = i
        rec["inherits_base"] = v.get("inherits_base", v.get("same_as_base"))
        rec["inherited_slots"] = sorted(k for k in SLOTS if k not in own and app.get(k) not in (None, [], {}))
        rec["_variant"] = True
        out.append(rec)
    return out


def prepare(arm, recs, audit):
    """Return records whose applications are the analysis unit, each app carrying
    `_variant` and `_inherited` (slot names whose evidence came from the base protocol)."""
    nested = any(a.get("variants") for r in recs for a in (r.get("applications") or []))
    if nested:
        drift = 0
        for r in recs:
            new = []
            for a in r.get("applications") or []:
                m = materialise(a)
                for x in m:
                    if x["_variant"]:
                        derive(x, r)
                    else:
                        c0 = copy.deepcopy(x.get("coverage"))
                        derive(x, r)
                        drift += c0 != x["coverage"]
                    x["_inherited"] = set(x["inherited_slots"])
                new.extend(m)
            r["applications"] = new
        audit[f"{arm}_split_in_memory_base_rederive_changed"] = drift
        return recs
    agree = total = 0
    for r in recs:
        base = {}
        for a in r.get("applications") or []:
            isvar = ("variant_note" in a) or ("inherits_base" in a)
            a["_variant"] = isvar
            if not isvar:
                base[a.get("app")] = a
                a["_inherited"] = set()
                continue
            b = base.get(a.get("app"))
            inf = set()
            if b is not None:
                inf = {k for k in SLOTS if b.get(k) not in (None, [], {}) and strip(a.get(k)) == strip(b.get(k))}
            # a slot the 09-21 migration flagged is inherited whatever the comparison says
            for k in SLOTS:
                v = a.get(k)
                if isinstance(v, dict) and v.get("evidence_inherited"):
                    inf.add(k)
            if a.get("inherited_slots"):
                # markers written by split_variants itself (or restored on 2026-09-26) are
                # the record of what was copied; use them, and report how often inference
                # would have agreed with the ones split_variants wrote
                if not a.get("markers_recovered"):
                    total += 1
                    agree += inf == set(a["inherited_slots"])
                inf = set(a["inherited_slots"]) | {k for k in SLOTS if isinstance(a.get(k), dict) and a[k].get("evidence_inherited")}
            a["_inherited"] = inf
    audit[f"{arm}_surviving_markers_agree"] = f"{agree}/{total}"
    return recs


def own_only(cov, inherited):
    c = dict(cov)
    for s in inherited:
        k = COV_OF.get(s, s)
        if c.get(k) is True:
            c[k] = False
    return c


def frac(cov):
    j = [v for v in cov.values() if v is not None]
    return (sum(1 for v in j if v) / len(j)) if j else None


# --------------------------------------------------------------------- weights
def cancer_design(corpus_ids):
    head = {}
    for l in open(os.path.join(ROOT, "scripts", "manifest.csv"), encoding="utf-8"):
        if l.startswith("# stratum"):
            p = l.strip().split(",")
            head[p[1]] = (int(p[3]), int(p[5]))
    main = csv_rows(os.path.join(ROOT, "scripts", "manifest.csv"))
    cell_of = {r["pmid"]: r["stratum"] for r in main}
    for r in csv_rows(os.path.join(ROOT, "topup", "cancer_manifest.csv")):
        cell_of.setdefault(r["pmcid"], r["stratum"])
    frame = {h: v[0] for h, v in head.items()}
    main_n = collections.Counter(r["stratum"] for r in main)
    main_q = collections.Counter(r["stratum"] for r in main if r["pmid"] in corpus_ids)
    return frame, main_n, main_q, cell_of


def immunology_design(corpus_ids):
    st = json.load(open(os.path.join(ROOT, "immunology", "strata.json")))
    frame = {f"{s['stratum']}|{s['window']}": s["eligible"] for s in st}
    main = csv_rows(os.path.join(ROOT, "immunology", "manifest.csv"))
    cell_of = {r["pmcid"]: f"{r['stratum']}|{r['window']}" for r in main}
    for r in csv_rows(os.path.join(ROOT, "topup", "immunology_manifest.csv")):
        cell_of.setdefault(r["pmcid"], f"{r['stratum']}|{r['window']}")
    main_n = collections.Counter(f"{r['stratum']}|{r['window']}" for r in main)
    main_q = collections.Counter(f"{r['stratum']}|{r['window']}" for r in main if r["pmcid"] in corpus_ids)
    return frame, main_n, main_q, cell_of


def neuro_design(corpus_ids):
    st = json.load(open(os.path.join(ROOT, "neuroscience", "strata.json")))
    frame = {f"{s['stratum']}|{s['window']}": s["eligible"] for s in st}
    stop = json.load(open(os.path.join(ROOT, "neuroscience", "stop.json")))["stop_screen_order"]
    draw = csv_rows(os.path.join(ROOT, "neuroscience", "draw.csv"))
    cell_of = {r["pmcid"]: f"{r['stratum']}|{r['window']}" for r in draw}
    screened = [r for r in draw if int(r["screen_order"]) <= stop]
    main_n = collections.Counter(cell_of[r["pmcid"]] for r in screened)
    main_q = collections.Counter(cell_of[r["pmcid"]] for r in screened if r["pmcid"] in corpus_ids)
    return frame, main_n, main_q, cell_of, screened


# --------------------------------------------------------------------- estimators
def record_rows(recs, w):
    """One tuple per application-record: (paper index, weight, app dict)."""
    out = []
    for i, r in enumerate(recs):
        for a in r["applications"]:
            out.append((i, w[i], r, a))
    return out


def estimates(recs, w):
    """Every paper- and record-level quantity as a flat dict {name: value}."""
    E = {}
    rows = record_rows(recs, w)
    W = sum(x[1] for x in rows) or 1.0

    def wmean(vals):
        num = sum(wt * v for wt, v in vals if v is not None)
        den = sum(wt for wt, v in vals if v is not None)
        return num / den if den else None

    E["described"] = wmean([(wt, frac(a["coverage"])) for _, wt, _, a in rows])
    E["specified"] = wmean([(wt, frac(a["coverage_parameterised"])) for _, wt, _, a in rows])
    E["described_own"] = wmean([(wt, frac(own_only(a["coverage"], a["_inherited"]))) for _, wt, _, a in rows])
    E["specified_own"] = wmean([(wt, frac(own_only(a["coverage_parameterised"], a["_inherited"]))) for _, wt, _, a in rows])
    E["base_only_described"] = wmean([(wt, frac(a["coverage"])) for _, wt, _, a in rows if not a["_variant"]])
    E["base_only_specified"] = wmean([(wt, frac(a["coverage_parameterised"])) for _, wt, _, a in rows if not a["_variant"]])

    def allof(cov, val):
        j = [v for v in cov.values() if v is not None]
        return None if not j else float(all(v for v in j) if val else not any(v for v in j))
    E["complete_described"] = wmean([(wt, allof(a["coverage"], True)) for _, wt, _, a in rows])
    E["complete_specified"] = wmean([(wt, allof(a["coverage_parameterised"], True)) for _, wt, _, a in rows])
    E["none_described"] = wmean([(wt, allof(a["coverage"], False)) for _, wt, _, a in rows])
    for s in N.COVERAGE_SLOTS + ["sample.section_um"]:
        E[f"slot:{s}:described"] = wmean([(wt, None if a["coverage"].get(s) is None else float(a["coverage"][s])) for _, wt, _, a in rows])
        E[f"slot:{s}:specified"] = wmean([(wt, None if a["coverage_parameterised"].get(s) is None else float(bool(a["coverage_parameterised"][s]))) for _, wt, _, a in rows])
    for app in APPS:
        sub = [(wt, a) for _, wt, _, a in rows if a.get("app") == app]
        E[f"app:{app}:described"] = wmean([(wt, frac(a["coverage"])) for wt, a in sub])
        E[f"app:{app}:specified"] = wmean([(wt, frac(a["coverage_parameterised"])) for wt, a in sub])
        E[f"app:{app}:share"] = sum(wt for wt, _ in sub) / W
    # ---- MDAR, qualifying papers only (recs passed in are qualifying)
    pw = list(zip(recs, w))
    for item in N.MDAR_ITEMS:
        judged = [(wt, (r.get("mdar") or {}).get(item, "not_met")) for r, wt in pw]
        judged = [(wt, v) for wt, v in judged if v in ("met", "partial", "not_met")]
        den = sum(wt for wt, _ in judged)
        E[f"mdar:{item}:met"] = (sum(wt for wt, v in judged if v == "met") / den) if den else None
        E[f"mdar:{item}:partial"] = (sum(wt for wt, v in judged if v == "partial") / den) if den else None
    for sub in ("antibodies_resolvable", "antibodies_incl_clone"):
        judged = [(wt, (r.get("mdar") or {}).get(sub)) for r, wt in pw]
        judged = [(wt, v) for wt, v in judged if v in ("met", "partial", "not_met")]
        den = sum(wt for wt, _ in judged)
        E[f"mdar:{sub}:met"] = (sum(wt for wt, v in judged if v == "met") / den) if den else None
    # every commercial primary fully identified (catalogue AND RRID), per paper
    def prim(r):
        return [ab for ab in r.get("antibodies") or [] if ab.get("role") == "primary"]
    def ok_vacuous(r):
        return bool(r.get("antibodies")) and all(ab.get("catalogue") and ab.get("rrid") for ab in prim(r) if ab.get("vendor"))
    def has_comm(r):
        return any(ab.get("vendor") for ab in prim(r))
    Wp = sum(w) or 1.0
    E["papers_all_commercial_full:as_scripted"] = sum(wt for r, wt in pw if ok_vacuous(r)) / Wp
    den = sum(wt for r, wt in pw if has_comm(r))
    E["papers_all_commercial_full:strict"] = (sum(wt for r, wt in pw if has_comm(r) and ok_vacuous(r)) / den) if den else None
    # per-primary identification (weighted by paper weight)
    ab = [(wt, a) for r, wt in pw for a in prim(r)]
    Wa = sum(wt for wt, _ in ab) or 1.0
    E["primaries:supplier"] = sum(wt for wt, a in ab if a.get("vendor")) / Wa
    E["primaries:catalogue"] = sum(wt for wt, a in ab if a.get("catalogue")) / Wa
    E["primaries:rrid"] = sum(wt for wt, a in ab if a.get("rrid")) / Wa
    comm = [(wt, a) for wt, a in ab if a.get("vendor")]
    Wc = sum(wt for wt, _ in comm) or 1.0
    E["primaries:commercial_all_three"] = sum(wt for wt, a in comm if a.get("catalogue") and a.get("rrid")) / Wc
    E["primaries:commercial_resolvable"] = sum(wt for wt, a in comm if N.antibody_identification_level(a) in ("rrid", "vendor_catalogue")) / Wc
    return E


def boot(recs, cells, weight_of_cell, reps, seed=20260926):
    """Stratified cluster bootstrap over papers. Returns {name: (lo, hi)}."""
    rng = random.Random(seed)
    by = collections.defaultdict(list)
    for i, c in enumerate(cells):
        by[c].append(i)
    draws = collections.defaultdict(list)
    for _ in range(reps):
        idx = []
        for c, members in by.items():
            idx.extend(rng.choice(members) for _ in members)
        rs = [recs[i] for i in idx]
        ws = [weight_of_cell[cells[i]] for i in idx]
        for k, v in estimates(rs, ws).items():
            if v is not None:
                draws[k].append(v)
    ci = {}
    for k, v in draws.items():
        v.sort()
        ci[k] = (v[int(0.025 * len(v))], v[min(len(v) - 1, int(0.975 * len(v)))])
    return ci


def prevalence(main_n, main_q, frame, reps, members=None, seed=7):
    """Weighted share of the frame whose papers qualify; stratified bootstrap over the
    resolved draw. `members` = {cell: [0/1,...]}."""
    def est(nq):
        tot = sum(frame[h] for h in nq)
        return sum(frame[h] * q / n for h, (n, q) in nq.items()) / tot
    nq = {h: (main_n[h], main_q[h]) for h in main_n if h in frame}
    point = est(nq)
    unw = sum(q for _, q in nq.values()) / sum(n for n, _ in nq.values())
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        b = {}
        for h, (n, q) in nq.items():
            k = sum(1 for _ in range(n) if rng.random() < q / n)
            b[h] = (n, k)
        vals.append(est(b))
    vals.sort()
    return point, unw, (vals[int(0.025 * reps)], vals[int(0.975 * reps) - 1]), nq


# --------------------------------------------------------------------- main
def main():
    audit = {}
    results = {}
    for arm, sub in (("cancer", "cancer"), ("immunology", "immunology"), ("neuroscience", "neuroscience")):
        recs = jl(os.path.join(SNAP, sub, "papers.jsonl"))
        verdicts = N.read_domain_verdicts(os.path.join(SNAP, sub, "domain_review.csv"))
        excl = [r for r in recs if verdicts.get(((r.get("ids") or {}).get("doi") or "").lower()) == "exclude"]
        recs = [r for r in recs if r not in excl]
        audit[f"{arm}_domain_excluded"] = [pmcid(r) for r in excl]
        recs = prepare(arm, recs, audit)
        q = [r for r in recs if qualifying(r)]
        ids = {pmcid(r) for r in q}
        if arm == "cancer":
            frame, main_n, main_q, cell_of = cancer_design(ids)
        elif arm == "immunology":
            frame, main_n, main_q, cell_of = immunology_design(ids)
        else:
            frame, main_n, main_q, cell_of, screened = neuro_design(ids)
        missing = [pmcid(r) for r in q if pmcid(r) not in cell_of]
        audit[f"{arm}_qualifying_without_cell"] = missing
        q = [r for r in q if pmcid(r) in cell_of]
        cells = [cell_of[pmcid(r)] for r in q]
        read_q = collections.Counter(cells)
        Q = {h: frame[h] * main_q[h] / main_n[h] for h in main_n if h in frame and main_n[h]}
        wcell = {h: Q.get(h, 0.0) / read_q[h] for h in read_q}
        w = [wcell[c] for c in cells]
        unw = estimates(q, [1.0] * len(q))
        wtd = estimates(q, w)
        ci_u = boot(q, cells, {h: 1.0 for h in read_q}, REPS)
        ci_w = boot(q, cells, wcell, REPS, seed=20260927)
        prev = prevalence(main_n, main_q, frame, REPS)
        results[arm] = {
            "papers_in_corpus": len(recs) + len(excl), "domain_excluded": len(excl),
            "qualifying": len(q), "negatives": len(recs) - len([r for r in recs if qualifying(r)]),
            "application_records": sum(len(r["applications"]) for r in q),
            "materialised_variants": sum(1 for r in q for a in r["applications"] if a["_variant"]),
            "records_by_app": dict(collections.Counter(a.get("app") for r in q for a in r["applications"])),
            "cells": {h: {"frame": frame.get(h), "resolved_draw": main_n[h], "qualifying_in_draw": main_q[h],
                          "qualifying_read": read_q[h], "weight": round(wcell.get(h, 0), 3)} for h in sorted(set(main_n) | set(read_q))},
            "unweighted": unw, "weighted": wtd,
            "ci_unweighted": ci_u, "ci_weighted": ci_w,
            "prevalence": {"weighted": prev[0], "unweighted_draw": prev[1], "ci_weighted": prev[2]},
        }
        # inherited-slot counts, for the Methods sentence
        st = inh = 0
        for r in q:
            for a in r["applications"]:
                for s, v in a["coverage"].items():
                    if v:
                        st += 1
                        inh += any(COV_OF.get(x, x) == s for x in a["_inherited"])
        results[arm]["stated_slots"] = st
        results[arm]["stated_slots_inherited"] = inh
        print(arm, "done", flush=True)
    json.dump({"audit": audit, "results": results, "snapshot": SNAP, "reps": REPS},
              open(os.path.join(OUT, "results.json"), "w"), indent=1, default=list)
    print(json.dumps(audit, indent=1, default=list))


if __name__ == "__main__":
    main()
