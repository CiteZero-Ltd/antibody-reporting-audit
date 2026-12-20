# -*- coding: utf-8 -*-
"""Gate A1, fifth Results batch: Results 6, technique.

Thirteen figures from two hashed tables, each checked against the v0.4 Results section in the
export's own printed form before anything is written or registered. No expected figure is typed.

Two naming points this script states rather than assumes. In completeness_two_rules_2026-12-07.csv
the two completeness rules are called `lenient` and `strict`, which are v0.4's September rule and
all-steps rule respectively; the mapping is asserted here by the figures matching, and a wrong
mapping would put every one of the eight out by whole points. And `silence_reliance_2026-12-07.csv`
carries two extra rows, `IF retrieval` and `IHC retrieval`, whose `lenient_complete_protocols` column
is not a count of complete protocols at all but the field's whole protocol count, with the exemption
count beside it: v0.4 quotes the IHC pair as "136 of 780", so this script takes those two from that
row and says so.

Results 6's remaining figure, the share of western blots that never mention washes, is not in either
table; what this script could not find and did not approximate is printed at the end.
"""
import collections, csv, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
SC = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation", "scoring")
TWO = os.path.join(SC, "completeness_two_rules_2026-12-07.csv")
SIL = os.path.join(SC, "silence_reliance_2026-12-07.csv")
MSS = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_section_6_technique_2026-12-13.txt")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-12b.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

two = list(csv.DictReader(io.open(TWO, encoding="utf-8")))
sil = list(csv.DictReader(io.open(SIL, encoding="utf-8")))
print("Results 6, technique")
print("")
print("A-0156 item 6: every column used as a factor or key, with its values")
for c in ("level", "quantity", "group"):
    print("   two_rules.%-9s %s" % (c, dict(sorted(collections.Counter(x[c] for x in two).items()))))
print("   silence.group    %s" % [x["group"] for x in sil])
print("")

proto = {(x["quantity"], x["group"]): x for x in two if x["level"] == "protocol"}
silence = {x["group"]: x for x in sil}
TECH = ("WB", "IHC", "IF", "ICC", "FACS")

text = io.open(MSS, encoding="utf-8").read()
lines = text.split("\n")
start = next(i for i, l in enumerate(lines) if l.strip() == "## Results")
end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if l.startswith("## "))
results = "\n".join(lines[start:end])

jobs = []   # (key, value, transform, source, selector, printed-form to look for)
for t in TECH:
    r = proto[("protocol_complete_lenient", t)]
    jobs.append(("complete_september_%s" % t, float(r["value"]), "round 1 percent", TWO,
                 "quantity == protocol_complete_lenient (v0.4's September rule), group == %s, "
                 "protocol level, weighted, over %s protocols; v0.4 prints no interval for this "
                 "figure and none is claimed" % (t, r["n"])))
for t in ("WB", "FACS", "IHC"):
    r = proto[("protocol_complete_strict", t)]
    jobs.append(("complete_all_steps_%s" % t, float(r["value"]), "round 1 percent", TWO,
                 "quantity == protocol_complete_strict (v0.4's all-steps rule), group == %s, "
                 "protocol level, weighted, over %s protocols; no interval printed or claimed"
                 % (t, r["n"])))
for t in ("FACS", "IHC", "WB"):
    r = silence[t]
    jobs.append(("silence_share_%s" % t, float(r["pct"]), "round 1 percent", SIL,
                 "group == %s, of_which_rely_on_silence %s over lenient_complete_protocols %s, "
                 "unweighted protocol counts"
                 % (t, r["of_which_rely_on_silence"], r["lenient_complete_protocols"])))
r = silence["IHC retrieval"]
jobs.append(("ihc_retrieval_exempt", float(r["of_which_rely_on_silence"]), "integer", SIL,
             "group == IHC retrieval, of_which_rely_on_silence: protocols exempt from antigen "
             "retrieval only because the sample preparation was not stated; unweighted count"))
jobs.append(("ihc_protocols_total", float(r["lenient_complete_protocols"]), "integer", SIL,
             "group == IHC retrieval, lenient_complete_protocols: in this row the column holds the "
             "field's whole protocol count, not a count of complete protocols, which is why v0.4 "
             "quotes the pair as a share of it; unweighted count"))

print("A-0104 item 3: each figure built from its table and looked for in the v0.4 Results section")
missing = []
printed = {}
for key, val, tr, src, sel in jobs:
    s = REG.fmt(val, tr)
    printed[key] = s
    ok = s in results
    if not ok:
        missing.append((key, s))
    print("   %-28s %-8s %s" % (key, s, "found" if ok else "NOT FOUND"))
if missing:
    print("")
    print("REFUSED: %d figures do not occur in the v0.4 Results section; nothing written or "
          "registered:" % len(missing))
    for key, s in missing:
        print("   %-28s %s" % (key, s))
    raise SystemExit(1)
print("   all %d occur in the export exactly as built, so lenient maps to v0.4's September rule and "
      "strict to its all-steps rule" % len(jobs))
print("")

print("v0.4 numbers in Results 6 that this script does NOT wire, with the reason:")
print("   66.7%  the share of western blot protocols that never mention washes. Neither table")
print("      carries a wash column: completeness_two_rules has only the two rules and the two wash")
print("      VARIANTS at paper level, and silence_reliance counts exemptions, not silence about")
print("      washes. The re-read session reports the same absence across all 63 pack columns. Left")
print("      unwired rather than approximated from a variant that means something else.")
print("")

REG.set_deliverable(OUT)
for key, val, tr, src, sel in jobs:
    REG.emit(val, "results6:%s" % key, source_file=src, selector=sel, transform=tr)

body = """Results 6, technique. Produced by results6_technique_2026-12-13.py from
completeness_two_rules_2026-12-07.csv and silence_reliance_2026-12-07.csv; every number is registered
in numbers_register_2026-12-12.csv and occurs in the v0.4 export exactly as printed here.

Complete protocols, by technique:

| technique | September rule | all-steps rule |
| --- | --- | --- |
| Western blot | %s | %s |
| Immunohistochemistry | %s | %s |
| Immunofluorescence | %s | not quoted in Results 6 |
| Immunocytochemistry | %s | not quoted in Results 6 |
| Flow cytometry | %s | %s |

The source calls the two rules `lenient` and `strict`. They are v0.4's September rule and all-steps
rule: every one of the eight figures above matches the export under that mapping, and a wrong mapping
would put each of them out by whole points.

How complete protocols reach that status, unweighted protocol counts:

| technique | complete protocols relying on at least one unmentioned step |
| --- | --- |
| Flow cytometry | %s |
| Immunohistochemistry | %s |
| Western blot | %s |

Antigen retrieval was exempt for %s of the %s immunohistochemistry protocols only because the sample
preparation was not stated. In that row of silence_reliance the `lenient_complete_protocols` column
holds the field's whole protocol count rather than a count of complete protocols, which is why v0.4
quotes the pair as a share of it; this script takes both numbers from that row and nothing else.

Not produced here: the %s of western blot protocols that never mention washes. Neither table carries
a wash column, and the paper-level wash variants mean something different, so the figure is left
pointing at whatever produced it rather than approximated.
""" % (printed["complete_september_WB"], printed["complete_all_steps_WB"],
       printed["complete_september_IHC"], printed["complete_all_steps_IHC"],
       printed["complete_september_IF"], printed["complete_september_ICC"],
       printed["complete_september_FACS"], printed["complete_all_steps_FACS"],
       printed["silence_share_FACS"], printed["silence_share_IHC"], printed["silence_share_WB"],
       printed["ihc_retrieval_exempt"], printed["ihc_protocols_total"], "66.7%")

with GUARD.open_for_write(OUT) as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
print("registered %d rows for Results 6" % len(jobs))
