# -*- coding: utf-8 -*-
"""B12 (A-0173 item 6): the headline figures with the supplementary-unread papers excluded.

Validation first: the script reproduces the delivered values from the same file before it writes
anything, and refuses otherwise. Same design and bootstrap as every other figure.
"""
import collections, csv, hashlib, importlib.util, io, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CO = os.path.expanduser("~/mnt/startup/manuscript-corpus")
PACK = os.path.join(ROOT, "11_manual_check", "validation", "stats_pack_2026-12-07b")
KITP = os.path.join(PACK, "papers.csv")
SEPTP = os.path.join(CO, "Claude outputs", "analysis-files-2026-09-29", "papers.csv")
LEVP = os.path.join(ROOT, "11_manual_check", "validation", "scoring", "paper_level_kit_2026-12-07.csv")
OUT = os.path.join(HERE, "results_sensitivity_supplementary_unread_2026-12-14.txt")
SEED, REPS = 20261204, 2000
FIELDS = ("cancer", "immunology", "neuroscience")

def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    sys.modules[n] = m; s.loader.exec_module(m); return m

kit = list(csv.DictReader(io.open(KITP, encoding="utf-8", errors="replace")))
sept = {r["paper_id"]: r for r in csv.DictReader(io.open(SEPTP, encoding="utf-8", errors="replace"))}
lev = list(csv.DictReader(io.open(LEVP, encoding="utf-8", errors="replace")))
unread = {p for p, r in sept.items() if str(r["supp_unread"]).strip() in ("1", "1.0", "True", "true")}
excluded = [r for r in kit if r["paper_id"] in unread]

OUTCOMES = [("identifies_every_primary", "identifies_every_primary"),
            ("all_protocols_complete_september", "all_protocols_complete"),
            ("fully_reproducible_september", "fully_reproducible")]

def wm(rows, col):
    rs = [r for r in rows if r[col] not in ("", "NA", None)]
    den = sum(float(r["weight"]) for r in rs)
    return (100.0 * sum(float(r[col]) * float(r["weight"]) for r in rs) / den) if den else float("nan")

def table(rows, col):
    v = {f: wm([r for r in rows if r["field"] == f], col) for f in FIELDS}
    v["balanced"] = sum(v[f] for f in FIELDS) / 3.0
    return v

bad = []
for col, pubname in OUTCOMES:
    for f in FIELDS:
        got = wm([r for r in kit if r["field"] == f], col)
        pub = [x for x in lev if x["quantity"] == pubname and x["field"] == f]
        if not pub:
            bad.append("%s/%s: no published row named %s" % (col, f, pubname))
            continue
        if abs(got - float(pub[0]["value"])) > 1e-4:
            bad.append("%s/%s: computed %.4f, published %s" % (col, f, got, pub[0]["value"]))
if bad:
    print("REFUSED: the delivered values are not reproduced. Nothing written or registered.")
    for b in bad:
        print("   ", b)
    sys.exit(1)
print("validation: all %d delivered field values reproduce from papers.csv" % (len(OUTCOMES) * 3))

keep = [r for r in kit if r["paper_id"] not in unread]
print("excluded %d of %d papers; %d remain" % (len(excluded), len(kit), len(keep)))
base = {col: table(kit, col) for col, _ in OUTCOMES}
sens = {col: table(keep, col) for col, _ in OUTCOMES}

bystr = collections.defaultdict(list)
for r in keep:
    bystr[r["stratum"]].append(r)
order = sorted(bystr)
rnd = random.Random(SEED)
draws = collections.defaultdict(list)
for _i in range(REPS):
    res = []
    for st in order:
        pool = bystr[st]
        res.extend(rnd.choice(pool) for _k in range(len(pool)))
    for col, _ in OUTCOMES:
        t = table(res, col)
        for k, v in t.items():
            draws[(col, k)].append(v)
def pct(vals, q):
    s = sorted(vals); i = (len(s) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)
ci = {k: (pct(v, 0.025), pct(v, 0.975)) for k, v in draws.items()}

RECIPE = ("supplementary-unread papers excluded, then papers resampled with replacement within each "
          "of the %d strata to the stratum's own size, %d replicates, seed %d, percentile interval, "
          "strata visited in sorted order" % (len(order), REPS, SEED))
stamp = subprocess.check_output(["date", "-u", "+%Y-%m-%d %H:%M"], text=True).strip()
byf = collections.Counter(r["field"] for r in excluded)
L = ["Sensitivity: the headline figures with the supplementary-unread papers excluded (B12)", "",
     "Written by 00_CONTROL/b12_supplementary_unread_sensitivity_2026-12-14.py, %s UTC." % stamp,
     "%d of the %d papers cite supplementary material the reading did not take in (cancer %d,"
     % (len(excluded), len(kit), byf["cancer"]),
     "immunology %d, neuroscience %d). They are excluded here and kept in the headline figures."
     % (byf["immunology"], byf["neuroscience"]), "",
     "| quantity | field | delivered | excluding the unread | 95% interval |", "|---|---|---|---|---|"]
for col, _ in OUTCOMES:
    for f in FIELDS + ("balanced",):
        L.append("| %s | %s | %.1f | %.1f | [%.1f-%.1f] |"
                 % (col, f, base[col][f], sens[col][f], ci[(col, f)][0], ci[(col, f)][1]))
L += ["", "Every delivered value was reproduced from papers.csv before this file was written.", ""]
body = "\n".join(L)
if u"—" in body:
    sys.exit("REFUSED: em dash")

REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG.set_deliverable(OUT)
n = 0
for col, _ in OUTCOMES:
    sel = ("stats_pack_2026-12-07b/papers.csv, %s, weighted, supplementary-unread papers excluded" % col)
    for f in FIELDS + ("balanced",):
        REG.emit(sens[col][f], "sensitivity:%s_%s_supp_read_only" % (col, f), source_file=KITP,
                 selector=sel, transform="round 1", source_recipe="point estimate; " + RECIPE)
        REG.emit(ci[(col, f)][0], "sensitivity:%s_%s_supp_read_only_ci_low" % (col, f), source_file=KITP,
                 selector=sel, transform="round 1", source_recipe=RECIPE)
        REG.emit(ci[(col, f)][1], "sensitivity:%s_%s_supp_read_only_ci_high" % (col, f), source_file=KITP,
                 selector=sel, transform="round 1", source_recipe=RECIPE)
        n += 3
REG.emit(len(excluded), "sensitivity:papers_excluded", source_file=SEPTP,
         selector="supp_unread true, joined to the kit basis", transform="integer")
n += 1
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write(body)
print("written: %s (%d bytes)" % (os.path.basename(OUT), os.path.getsize(OUT)))
print("registered %d rows" % n)
for col, _ in OUTCOMES:
    print("  %-34s balanced %.4f -> %.4f" % (col, base[col]["balanced"], sens[col]["balanced"]))
