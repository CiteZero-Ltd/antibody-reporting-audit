# -*- coding: utf-8 -*-
"""A-0216 item 1, second attempt: recompute the 25 interactively-emitted rows, with the B15 scoring.

My first attempt (reconstruct_stdin_rows_2026-12-19.py) read the completeness flags straight out of
the stats pack, which is the scoring BEFORE the B15 buffer rules. The rows' own recipe says "the B12
sensitivity re-run on the B15 scoring", so the flags must be recomputed from steps.csv with
`outcome_after` substituted from b15_buffer_rules_applied_2026-12-14b.csv. That is what this does.
The earlier comparison file is superseded by this one.

No agreement is asserted (A-0198 item 2): the register value, the recomputed value and the
difference are written out and the judgement is left to the reader.
Paths resolve from the deposit root (A-0230 item 1).
"""
import collections, csv, io, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEPOSIT = os.path.dirname(HERE) if os.path.basename(HERE) == "code" else HERE
DATA = os.path.join(DEPOSIT, "data")
SEED, REPS = 20261204, 2000
FIELDS = ("cancer", "immunology", "neuroscience")


def passes(step, outcome, essential):
    if step == "washes":
        return outcome >= 1
    return outcome == 2 or (outcome == 0 and essential == "0")


def pct(vals, q):
    s = sorted(vals); i = (len(s) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def main():
    rd = lambda n, e="utf-8-sig": list(csv.DictReader(io.open(os.path.join(DATA, n), encoding=e,
                                                              errors="replace")))
    steps = rd("steps.csv")
    pack = rd("papers_stats_pack_2026-12-07b.csv")
    sept = rd("papers_analysis_2026-09-29.csv")
    chg = {r["protocol_key"] + "|" + r["slot"]: r for r in rd("b15_buffer_rules_applied_2026-12-14b.csv")}
    papers = {r["paper_id"]: r for r in pack}
    print("steps %d | pack %d | b15 substitutions %d" % (len(steps), len(pack), len(chg)))
    print("step values:", dict(collections.Counter(x["step"] for x in steps).most_common(6)))

    proved = sum(1 for x in steps
                 if passes(x["step"], int(x["outcome"]), x["essential"]) == (x["pass_september"] == "1"))
    if proved != len(steps):
        out = os.path.join(HERE, "stdin_reconstruction_REFUSED_2026-12-19.txt")
        io.open(out, "w", encoding="utf-8").write(
            "REFUSED: September's rule reproduces only %d of %d step rows; nothing computed\n"
            % (proved, len(steps)))
        raise SystemExit("REFUSED: rule proves on %d of %d rows; reason in %s"
                         % (proved, len(steps), os.path.basename(out)))
    print("September's rule proved on all %d step rows" % proved)

    byproto = collections.defaultdict(list)
    for x in steps:
        byproto[x["protocol_key"]].append(x)
    bypaper = collections.defaultdict(list)
    for pk, r in byproto.items():
        bypaper[r[0]["paper_id"]].append(pk)

    def oc(x):
        k = x["protocol_key"] + "|" + x["step"]
        return int(chg[k]["outcome_after"]) if k in chg else int(x["outcome"])

    def pcomplete(pk):
        return all(passes(x["step"], oc(x), x["essential"]) for x in byproto[pk])

    ident = lambda pid: str(papers[pid].get("identifies_every_primary", "")).strip() in (
        "1", "1.0", "True", "true")
    flags = {}
    for pid, pks in bypaper.items():
        if pid not in papers:
            continue
        allc = all(pcomplete(pk) for pk in pks)
        idv = str(papers[pid].get("identifies_every_primary", "")).strip()
        flags[pid] = {"all_protocols_complete_september": 1.0 if allc else 0.0,
                      "fully_reproducible_september": ("" if idv in ("", "NA") else
                                                       (1.0 if (allc and ident(pid)) else 0.0))}
    print("papers with recomputed flags: %d" % len(flags))

    unread = {r["paper_id"] for r in sept
              if str(r.get("supp_unread", "")).strip() in ("1", "1.0", "True", "true")}
    keep = [r for r in pack if r["paper_id"] not in unread and r["paper_id"] in flags]
    print("kept after excluding the supplementary-unread: %d" % len(keep))

    def wm(rows, col):
        rs = [r for r in rows if flags[r["paper_id"]][col] != ""]
        den = sum(float(r["weight"]) for r in rs)
        return (100.0 * sum(float(flags[r["paper_id"]][col]) * float(r["weight"]) for r in rs) / den
                ) if den else float("nan")

    def table(rows, col):
        v = {f: wm([r for r in rows if r["field"] == f], col) for f in FIELDS}
        v["balanced"] = sum(v[f] for f in FIELDS) / 3.0
        return v

    MEAS = ("all_protocols_complete_september", "fully_reproducible_september")
    est = {m: table(keep, m) for m in MEAS}
    for m in MEAS:
        print("   %-36s %s" % (m, {k: round(v, 3) for k, v in est[m].items()}))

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
        for m in MEAS:
            for k, v in table(res, m).items():
                draws[(m, k)].append(v)
    ci = {k: (pct(v, 0.025), pct(v, 0.975)) for k, v in draws.items()}

    rec = {}
    for m in MEAS:
        for g in FIELDS + ("balanced",):
            stem = "sensb15:%s_%s_supp_read_only" % (m, g)
            rec[stem] = est[m][g]
            rec[stem + "_ci_low"], rec[stem + "_ci_high"] = ci[(m, g)]

    regp = sorted(f for f in os.listdir(DATA) if f.startswith("numbers_register_"))[-1]
    reg = {r["location"].split(":", 1)[1]: r
           for r in csv.DictReader(io.open(os.path.join(DATA, regp), encoding="utf-8"))
           if "<stdin>" in (r.get("producing_script") or "")}
    out = os.path.join(HERE, "stdin_rows_comparison_2026-12-19b.csv")
    big = 0
    with io.open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["location", "register_printed", "register_value_raw", "recomputed",
                    "difference", "note"])
        for loc in sorted(reg):
            r = reg[loc]
            if loc in rec:
                raw = float(r["value_raw"])
                d = rec[loc] - raw
                if abs(d) > 5e-5:
                    big += 1
                w.writerow([loc, r["number_as_printed"], r["value_raw"], "%.10f" % rec[loc],
                            "%.10f" % d, ""])
            else:
                w.writerow([loc, r["number_as_printed"], r["value_raw"], "", "",
                            "not reconstructible from this package: its source is "
                            "snapshots/2026-09-26-final/immunology/papers.jsonl, which the package "
                            "excludes (A-0199 item 2)"])
    print("\nregister read from data/%s" % regp)
    print("comparison written: code/%s" % os.path.basename(out))
    print("rows differing by more than half a printed digit: %d of %d compared" % (big, len(rec)))
    print("No agreement is asserted; the differences are in the file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
