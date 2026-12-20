# -*- coding: utf-8 -*-
"""B11 (A-0172 item 1): identification reported as two measures, obtainable and machine-resolvable.

Obtainable: the primary carries a supplier and a catalogue number.
Machine-resolvable: the primary carries a well-formed RRID (AB_ followed by digits, an optional
RRID: prefix allowed). Malformed spellings count as NOT machine-resolvable and are counted apart.
In-house reagents are excluded from both denominators and counted apart.
The composite stays as the union of the two.

Catalogue numbers and RRIDs come from the records, never from regex_ids (A-0171 item 4).
The script refuses to write unless the composite reproduces the delivered per-antibody figures.
"""
import collections, copy, csv, hashlib, importlib.util, io, json, os, random, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CO = os.path.expanduser("~/mnt/startup/manuscript-corpus")
PACK = os.path.join(ROOT, "11_manual_check", "validation", "stats_pack_2026-12-07b")
SNAP = os.path.join(CO, "snapshots", "2026-09-26-final")
KITS = os.path.join(CO, "reread_v2", "blind13_kit", "kit", "scripts")
OUT = os.path.join(HERE, "results_section_2_identification_two_measures_2026-12-14.txt")
SEED, REPS = 20261204, 2000

def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m

NORM_SHA = hashlib.sha256(io.open(os.path.join(KITS, "normalize.py"), "rb").read()).hexdigest()
if not NORM_SHA.startswith("f3a9fb31e751"):
    sys.exit("REFUSED: the kit normalize.py is not the module the figures were built with")
sys.path.insert(0, KITS)
N = _load("normalize", os.path.join(KITS, "normalize.py"))
ING = _load("ingest", os.path.join(KITS, "ingest.py"))
sys.path.pop(0)

PAPERS = os.path.join(PACK, "papers.csv")
ABS = os.path.join(PACK, "antibodies.csv")
pack = {r["paper_id"]: r for r in csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace"))}
RR = re.compile(r"^AB_[0-9]+$")

rows = []
for arm in ("cancer", "immunology", "neuroscience"):
    for line in io.open(os.path.join(SNAP, arm, "papers.jsonl"), encoding="utf-8"):
        rec = json.loads(line)
        pid = (rec.get("ids") or {}).get("pmcid") or rec.get("paper_id")
        if pid not in pack:
            continue
        d = copy.deepcopy(rec); ING.normalise(d)
        for a in (d.get("antibodies") or []):
            if (a.get("role") or "primary") != "primary" or N.reagent_class(a) != "antibody":
                continue
            rid = (a.get("rrid") or "").strip()
            core = rid[5:] if rid.upper().startswith("RRID:") else rid
            rows.append(dict(paper=pid, field=pack[pid]["field"], stratum=pack[pid]["stratum"],
                             weight=float(pack[pid]["weight"]),
                             obt=bool((a.get("vendor") or "").strip() and (a.get("catalogue") or "").strip()),
                             mr=bool(RR.match(core)), has_rrid=bool(rid),
                             inhouse=((a.get("provenance") or "").strip() == "in_house")))

# ---- validation: the composite over ALL primaries must reproduce antibodies.csv ----------------
ab = [r for r in csv.DictReader(io.open(ABS, encoding="utf-8", errors="replace")) if r["role"] == "primary"]
if len(ab) != len(rows):
    sys.exit("REFUSED: %d primary rows from the records against %d in antibodies.csv" % (len(rows), len(ab)))
def wpct(rs, sel, f=None):
    sub = [r for r in rs if (f is None or r["field"] == f)]
    return 100.0 * sum(float(r["weight"]) for r in sub if sel(r)) / sum(float(r["weight"]) for r in sub)
comp = lambda r: r["obt"] or r["mr"]
pub = {f: wpct(ab, lambda r: r["resolving_identifier"] == "1", f) for f in ("cancer", "immunology", "neuroscience")}
mine = {f: wpct(rows, comp, f) for f in pub}
off = {f: abs(pub[f] - mine[f]) for f in pub}
if max(off.values()) > 1e-9:
    print("REFUSED: the composite does not reproduce antibodies.csv. Nothing written.")
    for f in pub:
        print("   %-13s delivered %.6f, from the records %.6f" % (f, pub[f], mine[f]))
    sys.exit(1)
print("validation: the composite reproduces the delivered per-antibody figures to 1e-9 in all three fields")

elig = [r for r in rows if not r["inhouse"]]
inhouse_n = len(rows) - len(elig)
malformed = sum(1 for r in elig if r["has_rrid"] and not r["mr"])
both = sum(1 for r in elig if r["obt"] and r["mr"])
only_obt = sum(1 for r in elig if r["obt"] and not r["mr"])
only_mr = sum(1 for r in elig if r["mr"] and not r["obt"])
neither = sum(1 for r in elig if not r["obt"] and not r["mr"])

# ---- per-paper aggregates, for both levels and the bootstrap -----------------------------------
agg = {}
for r in elig:
    a = agg.setdefault(r["paper"], dict(field=r["field"], stratum=r["stratum"], weight=r["weight"],
                                       n=0, obt=0, mr=0, comp=0))
    a["n"] += 1
    a["obt"] += r["obt"]; a["mr"] += r["mr"]; a["comp"] += comp(r)
for a in agg.values():
    a["all_obt"] = int(a["obt"] == a["n"]); a["all_mr"] = int(a["mr"] == a["n"])
    a["all_comp"] = int(a["comp"] == a["n"])
papers = list(agg.values())
FIELDS = ("cancer", "immunology", "neuroscience")

def est(ps, measure, level):
    out = {}
    for f in FIELDS:
        sub = [p for p in ps if p["field"] == f]
        if level == "ab":
            num = sum(p["weight"] * p[measure] for p in sub); den = sum(p["weight"] * p["n"] for p in sub)
        else:
            num = sum(p["weight"] * p["all_" + measure] for p in sub); den = sum(p["weight"] for p in sub)
        out[f] = 100.0 * num / den if den else float("nan")
    out["balanced"] = sum(out[f] for f in FIELDS) / 3.0
    return out

point = {(m, l): est(papers, m, l) for m in ("obt", "mr", "comp") for l in ("ab", "paper")}

bystr = collections.defaultdict(list)
for p in papers:
    bystr[p["stratum"]].append(p)
order = sorted(bystr)
rnd = random.Random(SEED)
draws = collections.defaultdict(list)
for _i in range(REPS):
    res = []
    for st in order:
        pool = bystr[st]
        res.extend(rnd.choice(pool) for _k in range(len(pool)))
    for m in ("obt", "mr", "comp"):
        for l in ("ab", "paper"):
            e = est(res, m, l)
            for k, v in e.items():
                draws[(m, l, k)].append(v)
def pct(vals, q):
    s = sorted(vals); i = (len(s) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)
ci = {k: (pct(v, 0.025), pct(v, 0.975)) for k, v in draws.items()}

RECIPE = ("papers resampled with replacement within each of the %d strata to the stratum's own size, "
          "%d replicates, seed %d, percentile interval, strata visited in sorted order; the kit "
          "normalize.py sha256 %s was asserted before the run"
          % (len(order), REPS, SEED, NORM_SHA[:16]))
stamp = subprocess.check_output(["date", "-u", "+%Y-%m-%d %H:%M"], text=True).strip()
LBL = {("obt", "ab"): "obtainable, per antibody", ("mr", "ab"): "machine-resolvable, per antibody",
       ("comp", "ab"): "composite, per antibody", ("obt", "paper"): "obtainable, every primary",
       ("mr", "paper"): "machine-resolvable, every primary", ("comp", "paper"): "composite, every primary"}
L = ["Results 2. Identification as two measures (B11, A-0172 item 1)", "",
     "Written by 00_CONTROL/b11_two_identification_measures_2026-12-14.py, %s UTC." % stamp,
     "Obtainable means the primary carries a supplier and a catalogue number. Machine-resolvable",
     "means it carries a well-formed RRID. The composite is their union and is kept for continuity.",
     "In-house reagents are excluded from both denominators: %d of %d primary antibody rows." % (inhouse_n, len(rows)),
     "", "| measure | cancer | immunology | neuroscience | balanced |", "|---|---|---|---|---|"]
for key in (("obt", "ab"), ("mr", "ab"), ("comp", "ab"), ("obt", "paper"), ("mr", "paper"), ("comp", "paper")):
    p = point[key]
    L.append("| %s | %.1f [%.1f-%.1f] | %.1f [%.1f-%.1f] | %.1f [%.1f-%.1f] | %.1f [%.1f-%.1f] |"
             % (LBL[key], p["cancer"], ci[key + ("cancer",)][0], ci[key + ("cancer",)][1],
                p["immunology"], ci[key + ("immunology",)][0], ci[key + ("immunology",)][1],
                p["neuroscience"], ci[key + ("neuroscience",)][0], ci[key + ("neuroscience",)][1],
                p["balanced"], ci[key + ("balanced",)][0], ci[key + ("balanced",)][1]))
L += ["", "Overlap over the %d eligible primaries: %d carry both, %d are obtainable only, %d are"
      % (len(elig), both, only_obt, only_mr),
      "machine-resolvable only, and %d are neither. RRIDs that are present but malformed: %d."
      % (neither, malformed), ""]
body = "\n".join(L)
if u"—" in body:
    sys.exit("REFUSED: em dash")

REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG.set_deliverable(OUT)
SLUG = {"obt": "obtainable", "mr": "machine_resolvable", "comp": "identified_composite"}
LEV = {"ab": "per_antibody", "paper": "every_primary"}
n = 0
for m in ("obt", "mr", "comp"):
    for l in ("ab", "paper"):
        sel = ("role == primary, reagent_class == antibody, provenance != in_house; "
               + {"obt": "vendor and catalogue both present",
                  "mr": "rrid matches ^AB_[0-9]+$ after an optional RRID: prefix",
                  "comp": "either of the two"}[m]
               + ("; weighted over antibodies" if l == "ab" else "; all primaries of the paper, weighted over papers"))
        for f in FIELDS + ("balanced",):
            REG.emit(point[(m, l)][f], "results2:%s_%s_%s" % (SLUG[m], LEV[l], f),
                     source_file=os.path.join(SNAP, "cancer", "papers.jsonl"), selector=sel,
                     transform="round 1", source_recipe="point estimate; " + RECIPE)
            REG.emit(ci[(m, l, f)][0], "results2:%s_%s_%s_ci_low" % (SLUG[m], LEV[l], f),
                     source_file=os.path.join(SNAP, "cancer", "papers.jsonl"), selector=sel,
                     transform="round 1", source_recipe=RECIPE)
            REG.emit(ci[(m, l, f)][1], "results2:%s_%s_%s_ci_high" % (SLUG[m], LEV[l], f),
                     source_file=os.path.join(SNAP, "cancer", "papers.jsonl"), selector=sel,
                     transform="round 1", source_recipe=RECIPE)
            n += 3
for key, val, sel in (("in_house_primaries", inhouse_n, "provenance == in_house"),
                      ("malformed_rrids", malformed, "rrid present and not matching ^AB_[0-9]+$"),
                      ("both_measures", both, "obtainable and machine-resolvable"),
                      ("obtainable_only", only_obt, "obtainable and not machine-resolvable"),
                      ("machine_resolvable_only", only_mr, "machine-resolvable and not obtainable"),
                      ("neither_measure", neither, "neither measure")):
    REG.emit(val, "results2:%s" % key, source_file=os.path.join(SNAP, "cancer", "papers.jsonl"),
             selector=sel, transform="integer")
    n += 1
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write(body)
print("written: %s (%d bytes)" % (os.path.basename(OUT), os.path.getsize(OUT)))
print("registered %d rows" % n)
