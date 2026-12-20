# -*- coding: utf-8 -*-
"""A-0216 item 1: recompute the 25 register rows that were emitted interactively.

Those 25 rows name `<stdin>` as their producing script, so no file records how they were made.
This script recomputes them from the sources the rows themselves name, and writes a comparison
file. It does NOT assert agreement with the register (A-0198 item 2): it prints the register value,
the recomputed value and the difference, and leaves the judgement to the reader.

Paths resolve from the deposit root (A-0230 item 1).

Method, from the rows' own `source_recipe`: the B12 sensitivity re-run on the B15 scoring. Papers
whose supplementary the reading did not take in are excluded; the remainder are weighted by the
paper weight; the balanced figure is the mean of the three field figures. Intervals come from the
same bootstrap as B12: papers resampled with replacement within each stratum to the stratum's own
size, 2,000 replicates, seed 20261204, strata visited in sorted order, percentile ends. Rows with an
empty outcome are dropped, which is how fully_reproducible runs on the 1,190 basis.
"""
import collections, csv, io, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEPOSIT = os.path.dirname(HERE) if os.path.basename(HERE) == "code" else HERE
DATA = os.path.join(DEPOSIT, "data")
SEED, REPS = 20261204, 2000
FIELDS = ("cancer", "immunology", "neuroscience")
MEASURES = ("all_protocols_complete_september", "fully_reproducible_september")


def pick_register():
    c = [f for f in sorted(os.listdir(DATA)) if f.startswith("numbers_register_")]
    if not c:
        raise SystemExit("REFUSED: no numbers_register_*.csv in data/")
    return os.path.join(DATA, c[-1])


def wm(rows, col):
    rs = [r for r in rows if r[col] not in ("", "NA", None)]
    den = sum(float(r["weight"]) for r in rs)
    return (100.0 * sum(float(r[col]) * float(r["weight"]) for r in rs) / den) if den else float("nan")


def table(rows, col):
    v = {f: wm([r for r in rows if r["field"] == f], col) for f in FIELDS}
    v["balanced"] = sum(v[f] for f in FIELDS) / 3.0
    return v


def pct(vals, q):
    s = sorted(vals); i = (len(s) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def main():
    pack = list(csv.DictReader(io.open(os.path.join(DATA, "papers_stats_pack_2026-12-07b.csv"),
                                       encoding="utf-8-sig")))
    sept = list(csv.DictReader(io.open(os.path.join(DATA, "papers_analysis_2026-09-29.csv"),
                                       encoding="utf-8-sig")))
    print("values of supp_unread:",
          dict(collections.Counter(str(r.get("supp_unread", "")).strip() for r in sept)))
    unread = {r["paper_id"] for r in sept
              if str(r.get("supp_unread", "")).strip() in ("1", "1.0", "True", "true")}
    keep = [r for r in pack if r["paper_id"] not in unread]
    print("pack %d papers | supplementary-unread %d | kept %d"
          % (len(pack), len(pack) - len(keep), len(keep)))
    print("kept by field:", dict(collections.Counter(r["field"] for r in keep)))

    est = {m: table(keep, m) for m in MEASURES}
    bystr = collections.defaultdict(list)
    for r in keep:
        bystr[r["stratum"]].append(r)
    order = sorted(bystr)
    print("strata: %d, visited in sorted order" % len(order))
    rnd = random.Random(SEED)
    draws = collections.defaultdict(list)
    for _i in range(REPS):
        res = []
        for st in order:
            pool = bystr[st]
            res.extend(rnd.choice(pool) for _k in range(len(pool)))
        for m in MEASURES:
            for k, v in table(res, m).items():
                draws[(m, k)].append(v)
    ci = {k: (pct(v, 0.025), pct(v, 0.975)) for k, v in draws.items()}

    recomputed = {}
    for m in MEASURES:
        for g in FIELDS + ("balanced",):
            stem = "sensb15:%s_%s_supp_read_only" % (m, g)
            recomputed[stem] = est[m][g]
            recomputed[stem + "_ci_low"] = ci[(m, g)][0]
            recomputed[stem + "_ci_high"] = ci[(m, g)][1]
    print("recomputed %d of the 25 rows" % len(recomputed))

    regp = pick_register()
    reg = {}
    for r in csv.DictReader(io.open(regp, encoding="utf-8")):
        if "<stdin>" in (r.get("producing_script") or ""):
            reg[r["location"].split(":", 1)[1]] = r
    print("rows naming <stdin> in %s: %d" % (os.path.basename(regp), len(reg)))

    out = os.path.join(HERE, "stdin_rows_comparison_2026-12-19.csv")
    n_num = 0
    with io.open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["location", "register_printed", "register_value_raw", "recomputed",
                    "difference", "note"])
        for loc in sorted(reg):
            r = reg[loc]
            if loc in recomputed:
                try:
                    raw = float(r["value_raw"])
                    d = recomputed[loc] - raw
                    w.writerow([loc, r["number_as_printed"], r["value_raw"],
                                "%.10f" % recomputed[loc], "%.10f" % d, ""])
                    n_num += 1
                except ValueError:
                    w.writerow([loc, r["number_as_printed"], r["value_raw"], "", "",
                                "register value_raw is not numeric"])
            else:
                w.writerow([loc, r["number_as_printed"], r["value_raw"], "", "",
                            "not reconstructible from this package: its source is "
                            "snapshots/2026-09-26-final/immunology/papers.jsonl, which the "
                            "package excludes (A-0199 item 2)"])
    print("\ncomparison written: code/%s" % os.path.basename(out))
    print("rows compared numerically: %d; rows not reconstructible here: %d"
          % (n_num, len(reg) - n_num))
    print("\nNo agreement is asserted. The differences are in the file; read them there.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
