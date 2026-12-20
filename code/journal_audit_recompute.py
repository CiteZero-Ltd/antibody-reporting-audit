#!/usr/bin/env python3
"""Journal-policy audit and policy timeline, recomputed on the frozen snapshot, three arms.

2026-09-26. Replaces the 2026-09-22 tables, which were computed on 637 papers before the
supplement repair, the top-up waves, the value-conversion fix and the neuroscience arm.

Inputs: the snapshot corpora (via recompute_results.prepare, so neuroscience variants are
materialised the same way), `journal_audit/policies.csv` (23 journals, 2026-09-22) and
`journal_audit/neuro/policies_g*.csv` (24 neuroscience journals, 2026-09-26).

Per-paper measures, all over the paper's own primaries and protocols:
  resolvable  share of primary antibodies that resolve to one product (RRID, or vendor plus
              catalogue number; normalize.antibody_identification_level)
  validated   share of primaries with a validation statement
  rrid        share of primaries with an RRID
  all_comm    every commercial primary resolvable (papers with at least one commercial
              primary only)
  described / specified   mean coverage over the paper's application-records

Journal comparisons are paper-weighted (each paper counts once) with a cluster bootstrap over
papers for the difference, as in the 09-22 audit.
"""
import os, sys, csv, json, glob, re, random, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import normalize as N  # noqa: E402
import recompute_results as RR  # noqa: E402

SNAP = RR.SNAP
OUT = RR.OUT
AUD = os.path.join(ROOT, "journal_audit")

ALIASES = {
    "nature communications": "Nature Communications", "nat commun": "Nature Communications",
    "frontiers in immunology": "Frontiers in Immunology", "front immunol": "Frontiers in Immunology",
    "proc natl acad sci u s a": "PNAS", "proceedings of the national academy of sciences of the united states of america": "PNAS",
    "proceedings of the national academy of sciences": "PNAS",
    "journal of experimental clinical cancer research": "Journal of Experimental & Clinical Cancer Research",
    "journal of experimental clinical cancer research cr": "Journal of Experimental & Clinical Cancer Research",
    "j exp clin cancer res": "Journal of Experimental & Clinical Cancer Research",
    "j immunother cancer": "Journal for ImmunoTherapy of Cancer", "journal for immunotherapy of cancer": "Journal for ImmunoTherapy of Cancer",
    "science advances": "Science Advances", "sci adv": "Science Advances",
    "oncogene": "Oncogene", "elife": "eLife",
    "j exp med": "Journal of Experimental Medicine", "journal of experimental medicine": "Journal of Experimental Medicine",
    "mol cancer": "Molecular Cancer", "molecular cancer": "Molecular Cancer",
    "cell rep": "Cell Reports", "cell reports": "Cell Reports",
    "cancer res": "Cancer Research", "cancer research": "Cancer Research",
    "molecular cancer therapeutics": "Molecular Cancer Therapeutics",
    "eur j immunol": "European Journal of Immunology", "european journal of immunology": "European Journal of Immunology",
    "clin exp immunol": "Clinical and Experimental Immunology", "clinical and experimental immunology": "Clinical and Experimental Immunology",
    "allergy": "Allergy", "nature immunology": "Nature Immunology", "nat immunol": "Nature Immunology",
    "cancer immunology research": "Cancer Immunology Research", "cancer immunol res": "Cancer Immunology Research",
    "cancer discovery": "Cancer Discovery", "cancer discov": "Cancer Discovery",
    "mucosal immunology": "Mucosal Immunology", "mucosal immunol": "Mucosal Immunology",
    "sci immunol": "Science Immunology", "science immunology": "Science Immunology",
    "journal of immunology": "Journal of Immunology", "j immunol": "Journal of Immunology",
    "journal of allergy and clinical immunology": "Journal of Allergy and Clinical Immunology",
    "j allergy clin immunol": "Journal of Allergy and Clinical Immunology",
    "cellular and molecular immunology": "Cellular and Molecular Immunology", "cell mol immunol": "Cellular and Molecular Immunology",
    "journal of autoimmunity": "Journal of Autoimmunity", "j autoimmun": "Journal of Autoimmunity",
    "embo journal": "EMBO Journal", "embo j": "EMBO Journal", "plos biology": "PLoS Biology", "plos biol": "PLoS Biology",
    "nature cancer": "Nature Cancer", "cancer cell": "Cancer Cell", "cancer letters": "Cancer Letters",
    "immunohorizons": "ImmunoHorizons", "blood": "Blood", "immunity": "Immunity", "nature": "Nature",
    # neuroscience
    "acta neuropathol": "Acta Neuropathologica", "acta neuropathologica": "Acta Neuropathologica",
    "acta neuropathol commun": "Acta Neuropathologica Communications", "acta neuropathologica communications": "Acta Neuropathologica Communications",
    "alzheimer s dementia": "Alzheimer's & Dementia", "alzheimers dement": "Alzheimer's & Dementia",
    "annals of neurology": "Annals of Neurology", "ann neurol": "Annals of Neurology",
    "biological psychiatry": "Biological Psychiatry", "biol psychiatry": "Biological Psychiatry",
    "brain": "Brain", "brain pathol": "Brain Pathology", "brain pathology": "Brain Pathology",
    "fluids barriers cns": "Fluids and Barriers of the CNS", "fluids and barriers of the cns": "Fluids and Barriers of the CNS",
    "front aging neurosci": "Frontiers in Aging Neuroscience", "frontiers in aging neuroscience": "Frontiers in Aging Neuroscience",
    "front cell neurosci": "Frontiers in Cellular Neuroscience", "frontiers in cellular neuroscience": "Frontiers in Cellular Neuroscience",
    "front mol neurosci": "Frontiers in Molecular Neuroscience", "frontiers in molecular neuroscience": "Frontiers in Molecular Neuroscience",
    "front neurosci": "Frontiers in Neuroscience", "frontiers in neuroscience": "Frontiers in Neuroscience",
    "glia": "Glia", "j neurochem": "Journal of Neurochemistry", "journal of neurochemistry": "Journal of Neurochemistry",
    "j neuroinflammation": "Journal of Neuroinflammation", "journal of neuroinflammation": "Journal of Neuroinflammation",
    "j neurosci": "Journal of Neuroscience", "journal of neuroscience": "Journal of Neuroscience",
    "journal of neuroscience the official journal of the society for neuroscience": "Journal of Neuroscience",
    "mol brain": "Molecular Brain", "molecular brain": "Molecular Brain",
    "molecular neurodegeneration": "Molecular Neurodegeneration", "mol neurodegener": "Molecular Neurodegeneration",
    "mol psychiatry": "Molecular Psychiatry", "molecular psychiatry": "Molecular Psychiatry",
    "nat neurosci": "Nature Neuroscience", "nature neuroscience": "Nature Neuroscience",
    "neurobiol dis": "Neurobiology of Disease", "neurobiology of disease": "Neurobiology of Disease",
    "neuron": "Neuron", "neuropsychopharmacology": "Neuropsychopharmacology",
    "transl psychiatry": "Translational Psychiatry", "translational psychiatry": "Translational Psychiatry",
}
# Pages that returned 403 to every fetch on 2026-09-26: policy unknown, not absent.
# Neuron, Alzheimer's & Dementia, Brain Pathology, Glia and Journal of Neurochemistry were coded
# the same day from page text Rami supplied (policies_g5 to g9). None is left unretrieved.
UNRETRIEVED = set()
# Structured submission form with an antibody field, for the 23 journals coded on 09-22
# (derived from their rows: Nature Portfolio reporting summary; Cell Press / eLife KRT).
FORM_OLD = {"Nature", "Nature Communications", "Nature Immunology"}
NATURE_FAMILY = {"Nature", "Nature Communications", "Nature Immunology", "Nature Neuroscience"}
STABLE_RULES = {"Nature", "Nature Communications", "Nature Immunology", "Cancer Research",
                "Cancer Discovery", "Cancer Immunology Research", "Molecular Cancer Therapeutics",
                "Science Advances", "Oncogene"}


def norm_journal(j):
    k = re.sub(r"[^a-z ]", " ", (j or "").lower())
    k = re.sub(r"\s+", " ", k).strip()
    k = re.sub(r"^the ", "", k)
    k = re.sub(r" baltimore md.*$", "", k)
    return ALIASES.get(k, ALIASES.get(re.sub(r" cr$", "", k), j))


def policy_dir():
    """Where the policy files are, resolved from this script's own location.

    Three layouts hold them, and the first that resolves wins:
      1. the deposited package: <package>/data/ with data/journal_policy_neuroscience/
         (A-0230 item 1: the deposited copy resolves from the package root and nowhere else);
      2. the corpus tree: <root>/journal_audit/ with journal_audit/neuro/;
      3. the project share: <root>/output/journal_policy/ with the neuroscience files
         in the deposit beside it.
    Both the file of 23 journals and the neuroscience files must be present, or the next
    layout is tried; if none resolves the corpus layout is returned, so the error names it.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    up = os.path.dirname(here)
    cands = [
        (os.path.join(up, "data"), os.path.join(up, "data", "journal_policy_neuroscience")),
        (AUD, os.path.join(AUD, "neuro")),
        (os.path.join(ROOT, "output", "journal_policy"),
         os.path.join(os.path.dirname(os.path.dirname(ROOT)), "30_deposit", "data",
                      "journal_policy_neuroscience")),
    ]
    for base, neuro in cands:
        if os.path.exists(os.path.join(base, "policies.csv")) and glob.glob(
                os.path.join(neuro, "policies_g*.csv")):
            return base, neuro
    return AUD, os.path.join(AUD, "neuro")


def load_policies(superseded_out=None):
    """The coding the analysis uses, with the supersession rule stated rather than implied.

    Five neuroscience journals were coded twice on the same day: once in a g1-g4 file and again
    in a g5-g9 file. **Where a (journal, item) pair appears in both, the g5-g9 row governs.**
    The earlier row is not dropped silently: it is returned, and written to `superseded_out` with
    a `superseded_by` column when a path is given (A-0219 item 3).
    """
    base, neuro = policy_dir()
    rows = list(csv.DictReader(open(os.path.join(base, "policies.csv"), encoding="utf-8-sig")))
    for r in rows:
        r["_src"] = "policies.csv"
    first, recode = [], []
    for f in sorted(glob.glob(os.path.join(neuro, "policies_g*.csv"))):
        g = int(re.search(r"_g(\d)", os.path.basename(f)).group(1))
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            r["_src"] = os.path.basename(f)
            (first if g <= 4 else recode).append(r)
    governs = {(r["journal"], r["item"]): r["_src"] for r in recode}
    superseded = [r for r in first if (r["journal"], r["item"]) in governs]
    kept = [r for r in first if (r["journal"], r["item"]) not in governs]
    if superseded_out:
        with open(superseded_out, "w", encoding="utf-8-sig", newline="") as fh:
            cols = [c for c in superseded[0] if c != "_src"] + ["source_file", "superseded_by"]
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in superseded:
                d = dict(r); d["source_file"] = r["_src"]
                d["superseded_by"] = governs[(r["journal"], r["item"])]
                w.writerow(d)
    rows = rows + kept + recode
    pol = collections.defaultdict(dict)
    for r in rows:
        pol[r["journal"]][r["item"]] = r["status"]
    load_policies.rows = rows
    load_policies.superseded = superseded
    # harmonise: BMC journals' "full description of all resources" sentence names no
    # antibody; 09-22 coded it not_found, one neuro group coded it encouraged.
    for j in ("Journal of Neuroinflammation", "Molecular Neurodegeneration"):
        pol[j]["antibody_identification"] = "not_found"
    return pol


def paper_measures(r):
    prim = [a for a in r.get("antibodies") or [] if a.get("role") == "primary"]
    comm = [a for a in prim if a.get("vendor")]
    lvl = lambda a: N.antibody_identification_level(a) in ("rrid", "vendor_catalogue")  # noqa: E731
    apps = r["applications"]
    return {
        "n_primaries": len(prim),
        "resolvable": (sum(map(lvl, prim)) / len(prim)) if prim else None,
        "validated": (sum(1 for a in prim if (a.get("validation") or {}).get("stated")) / len(prim)) if prim else None,
        "rrid": (sum(1 for a in prim if a.get("rrid")) / len(prim)) if prim else None,
        "all_comm": (float(all(lvl(a) for a in comm))) if comm else None,
        "none_comm": (float(not any(lvl(a) for a in comm))) if comm else None,
        "described": sum(RR.frac(a["coverage"]) or 0 for a in apps) / len(apps),
        "specified": sum(RR.frac(a["coverage_parameterised"]) or 0 for a in apps) / len(apps),
    }


def mean(rows, k):
    v = [r[k] for r in rows if r[k] is not None]
    return (sum(v) / len(v), len(v)) if v else (None, 0)


def diff_ci(a, b, k, reps=2000, seed=11):
    va = [r[k] for r in a if r[k] is not None]
    vb = [r[k] for r in b if r[k] is not None]
    if not va or not vb:
        return None
    rng = random.Random(seed)
    d = []
    for _ in range(reps):
        x = [rng.choice(va) for _ in va]
        y = [rng.choice(vb) for _ in vb]
        d.append(sum(x) / len(x) - sum(y) / len(y))
    d.sort()
    return (sum(va) / len(va) - sum(vb) / len(vb), d[int(0.025 * reps)], d[int(0.975 * reps) - 1])


def main():
    pol = load_policies()
    audit = {}
    papers = []
    for arm in ("cancer", "immunology", "neuroscience"):
        recs = RR.jl(os.path.join(SNAP, arm, "papers.jsonl"))
        verdicts = N.read_domain_verdicts(os.path.join(SNAP, arm, "domain_review.csv"))
        recs = [r for r in recs if verdicts.get(((r.get("ids") or {}).get("doi") or "").lower()) != "exclude"]
        recs = RR.prepare(arm, recs, audit)
        for r in recs:
            if not RR.qualifying(r):
                continue
            j = norm_journal(r["ids"].get("journal"))
            m = paper_measures(r)
            m.update(arm=arm, pmcid=RR.pmcid(r), journal=j, raw_journal=r["ids"].get("journal"),
                     year=int(r["ids"].get("year") or 0))
            papers.append(m)
    with open(os.path.join(OUT, "papers_by_journal.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(papers[0].keys()))
        w.writeheader()
        from csv_nocomma import no_comma  # no comma inside a CSV field (SPSS import)
        w.writerows({k: no_comma(v) for k, v in row.items()} for row in papers)

    res = {}
    coded = [p for p in papers if p["journal"] in pol and p["journal"] not in UNRETRIEVED]
    res["papers_total"] = len(papers)
    res["papers_in_coded_journals"] = len(coded)
    res["papers_in_unretrieved_journals"] = sum(1 for p in papers if p["journal"] in UNRETRIEVED)
    res["journals_coded_with_papers"] = len({p["journal"] for p in coded})

    def idreq(p):
        return pol[p["journal"]].get("antibody_identification") == "required"

    def idnone(p):
        return pol[p["journal"]].get("antibody_identification") in ("not_found", "mentioned_no_requirement")

    def valreq(p):
        return pol[p["journal"]].get("antibody_validation") == "required"

    def valnone(p):
        return pol[p["journal"]].get("antibody_validation") in ("not_found", "mentioned_no_requirement")

    def form(p):
        j = p["journal"]
        return j in FORM_OLD or pol[j].get("antibody_form") == "required"

    def block(scope_name, rows):
        B = {}
        a = [p for p in rows if idreq(p)]
        b = [p for p in rows if idnone(p)]
        B["id_required"] = {"journals": len({p["journal"] for p in a}), "papers": len(a)}
        B["id_none"] = {"journals": len({p["journal"] for p in b}), "papers": len(b)}
        for k in ("resolvable", "all_comm", "none_comm", "described", "specified", "rrid"):
            B[f"id:{k}"] = {"required": mean(a, k), "none": mean(b, k), "diff": diff_ci(a, b, k)}
        va = [p for p in rows if valreq(p)]
        vb = [p for p in rows if valnone(p)]
        B["val_required"] = {"journals": sorted({p["journal"] for p in va}), "papers": len(va)}
        B["val_none_papers"] = len(vb)
        B["val:validated"] = {"required": mean(va, "validated"), "none": mean(vb, "validated"), "diff": diff_ci(va, vb, "validated")}
        vf = [p for p in va if form(p)]
        vp = [p for p in va if not form(p)]
        B["val:form_vs_prose"] = {"form": mean(vf, "validated"), "form_journals": sorted({p["journal"] for p in vf}),
                                  "prose": mean(vp, "validated"), "prose_journals": sorted({p["journal"] for p in vp}),
                                  "diff": diff_ci(vf, vp, "validated")}
        res[scope_name] = B

    block("all_three_arms", coded)
    block("cancer_immunology", [p for p in coded if p["arm"] != "neuroscience"])
    block("neuroscience", [p for p in coded if p["arm"] == "neuroscience"])

    # per-journal table
    by = collections.defaultdict(list)
    for p in papers:
        by[p["journal"]].append(p)
    jt = []
    for j, rows in sorted(by.items(), key=lambda kv: -len(kv[1])):
        P = pol.get(j, {})
        jt.append({"journal": j, "papers": len(rows), "arms": "+".join(sorted({p["arm"] for p in rows})),
                   "ab_id": "unretrieved" if j in UNRETRIEVED else P.get("antibody_identification", "not coded"),
                   "validation": "unretrieved" if j in UNRETRIEVED else P.get("antibody_validation", "not coded"),
                   "form": "unretrieved" if j in UNRETRIEVED else ("required" if (j in FORM_OLD or P.get("antibody_form") == "required") else ("not_found" if P else "not coded")),
                   "rrid_policy": "unretrieved" if j in UNRETRIEVED else P.get("rrid", "not coded"),
                   **{k: (round(mean(rows, k)[0], 4) if mean(rows, k)[0] is not None else None)
                      for k in ("resolvable", "all_comm", "validated", "rrid", "described", "specified")}})
    with open(os.path.join(OUT, "journal_table.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(jt[0].keys()))
        w.writeheader()
        w.writerows(jt)

    # ------------------------------------------------ timeline
    T = {}
    for scope, rows in (("cancer_immunology", [p for p in papers if p["arm"] != "neuroscience"]),
                        ("all_three_arms", papers)):
        yrs = {}
        for y in range(2021, 2026):
            ry = [p for p in rows if p["year"] == y]
            yrs[y] = {"n": len(ry), **{k: mean(ry, k)[0] for k in ("resolvable", "validated", "rrid", "described")}}
        T[f"by_year:{scope}"] = yrs
    for scope, fam in (("stable_rules_09-22_set", STABLE_RULES),
                       ("stable_rules_plus_nature_neuroscience", STABLE_RULES | {"Nature Neuroscience"})):
        a = [p for p in papers if p["journal"] in fam and p["year"] < 2023]
        b = [p for p in papers if p["journal"] in fam and p["year"] >= 2023]
        T[scope] = {"n_before": len(a), "n_after": len(b),
                    **{k: diff_ci(b, a, k) for k in ("resolvable", "validated", "described")}}
    jem = [p for p in papers if p["journal"] == "Journal of Experimental Medicine"]
    a = [p for p in jem if p["year"] < 2023]
    b = [p for p in jem if p["year"] >= 2023]
    T["jem"] = {"n_before": len(a), "n_after": len(b), "before": {k: mean(a, k)[0] for k in ("rrid", "resolvable", "described")},
                "after": {k: mean(b, k)[0] for k in ("rrid", "resolvable", "described")},
                **{k: diff_ci(b, a, k) for k in ("rrid", "resolvable", "described")}}
    bmc = [p for p in papers if p["journal"] in ("Journal of Experimental & Clinical Cancer Research", "Molecular Cancer")]
    a = [p for p in bmc if p["year"] < 2022]
    b = [p for p in bmc if p["year"] >= 2022]
    T["bmc"] = {"n_before": len(a), "n_after": len(b), "before": {k: mean(a, k)[0] for k in ("resolvable", "described")},
                "after": {k: mean(b, k)[0] for k in ("resolvable", "described")},
                **{k: diff_ci(b, a, k) for k in ("resolvable", "described")}}
    json.dump({"audit": res, "timeline": T}, open(os.path.join(OUT, "journal_audit.json"), "w"), indent=1, default=list)
    print(json.dumps({"audit": res, "timeline": T}, indent=1, default=list)[:12000])


if __name__ == "__main__":
    main()
