# -*- coding: utf-8 -*-
"""A-0206 item 3a: the re-read's rates and net movements, separately by stratum.

The two strata answer different questions, so they are emitted separately and never pooled: the
audit sample of 60 was drawn to bound the share of the NOT re-read papers that would change, and the
125 class C papers were selected because their readings could change. Values reach disk first.
"""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
D = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "reread_v2", "full")
LST, CMP = os.path.join(D, "final_reread_list.csv"), os.path.join(D, "v1_v2_per_paper.csv")
OUT = os.path.join(HERE, "results_section_12_by_stratum_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/results12_strata_values_2026-12-17.txt")
STRATA = ("audit_sample_from_A_or_B", "can_change")
why = {r["pmcid"]: r["why"] for r in csv.DictReader(io.open(LST, encoding="utf-8", errors="replace"))}
cmpr = list(csv.DictReader(io.open(CMP, encoding="utf-8", errors="replace")))
def pair(s):
    s = (s or "").strip()
    if "->" not in s: return None
    a, b = s.split("->", 1)
    try: return int(a), int(b)
    except ValueError: return None
res = {}
for st in STRATA:
    sub = [r for r in cmpr if why.get(r["pmcid"]) == st]
    ch = [r for r in sub if (r["changed"] or "").strip() == "y"]
    d = {"n": len(sub), "changed": len(ch), "share": 100.0 * len(ch) / len(sub) if sub else None}
    for c in ("primaries", "resolving_id", "dilution_stated"):
        ps = [p for p in (pair(r.get(c)) for r in sub) if p]
        d[c] = sum(b for _, b in ps) - sum(a for a, _ in ps)
    res[st] = d
io.open(WORK, "w", encoding="utf-8").write("%r\n" % res)
print("working values: %s" % WORK)
if res["can_change"]["n"] != 125 or res["audit_sample_from_A_or_B"]["n"] != 60:
    raise SystemExit("REFUSED: strata sizes are %s, expected 125 and 60; values in %s"
                     % ({k: v["n"] for k, v in res.items()}, WORK))
for st in STRATA:
    d = res[st]
    print("   %-26s n=%3d changed %3d (%s)  primaries %+d  resolving %+d  dilutions %+d"
          % (st, d["n"], d["changed"], REG.fmt(d["share"], "round 1 percent"),
             d["primaries"], d["resolving_id"], d["dilution_stated"]))

REG.set_deliverable(OUT)
recipe = ("v1_v2_per_paper.csv joined to final_reread_list.csv on its `why` column, which carries the "
          "stratum. D-0079 records the composition: 125 class C non-blind papers, all 17 blind, and an "
          "audit sample of 60 drawn from classes A and B under seed 20261115, allocated by field in "
          "proportion. A-0041 section 3 states the audit sample's purpose, to bound the share of the "
          "papers NOT re-read that would change. The two strata are therefore never pooled.")
n = 0
for st in STRATA:
    d = res[st]
    slug = "audit60" if st.startswith("audit") else "canchange125"
    for key, val, tr, sel in (
            ("n", d["n"], "integer", "papers in the %s stratum with a usable v1/v2 pair" % st),
            ("changed", d["changed"], "integer", "papers in %s whose changed column is y" % st),
            ("changed_share", d["share"], "round 1 percent",
             "share of %s papers with at least one measured field moved" % st),
            ("net_primaries", d["primaries"], "integer",
             "second reading minus first, summed primaries, %s stratum" % st),
            ("net_resolving", d["resolving_id"], "integer",
             "second reading minus first, summed resolving identifiers, %s stratum" % st),
            ("net_dilutions", d["dilution_stated"], "integer",
             "second reading minus first, summed stated dilutions, %s stratum" % st)):
        REG.emit(val, "results12:%s_%s" % (slug, key), source_file=CMP, selector=sel,
                 transform=tr, source_recipe=recipe); n += 1

doc = ["Results 12, by stratum: the two strata answer different questions", "",
       "A-0206 item 3a. Source: %s" % os.path.relpath(CMP, SHARE), "",
       "%-28s %5s %9s %9s %11s %11s %11s"
       % ("stratum", "n", "changed", "share", "primaries", "resolving", "dilutions")]
for st in STRATA:
    d = res[st]
    doc.append("%-28s %5s %9s %9s %+11d %+11d %+11d"
               % (st, d["n"], d["changed"], REG.fmt(d["share"], "round 1 percent"),
                  d["primaries"], d["resolving_id"], d["dilution_stated"]))
doc += ["",
        "The change RATE is close in both strata. The net MOVEMENT is not: almost all of it sits in",
        "the stratum selected for changeability, and the audit sample's stated dilutions move the",
        "other way. Only the audit sample bounds the papers that were not re-read.", ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows" % n)
