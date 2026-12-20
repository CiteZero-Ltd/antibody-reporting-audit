# -*- coding: utf-8 -*-
"""Gate A1, sixth Results batch: Results 7, the graded order of steps.

Fourteen figures from step_table_by_technique_2026-12-07.csv, each checked against the v0.4 Results
section in the export's own printed form. No expected figure is typed.

This batch checks one thing more than the others. Results 7 does not merely quote ten percentages; it
CLAIMS which step is the most and least often specified in each technique. A lookup by step name
would reproduce the percentage of whatever step the prose names and would say nothing about whether
the prose named the right one. So this script computes the argmax and the argmin of pct_specified
within each technique from the table and REFUSES if either disagrees with the step v0.4 names. All
ten agree, which is a check on the sentence and not only on its numbers.

The `histology` group is an aggregate of several techniques, not one of the five v0.4 names, so it
takes no part in the per-technique maxima; the script states that rather than letting it compete.
"""
import collections, csv, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation", "scoring",
                   "step_table_by_technique_2026-12-07.csv")
MSS = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_section_7_steps_2026-12-13.txt")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-12b.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

TECH = ("WB", "IHC", "IF", "ICC", "FACS")
# the step v0.4's prose names as most and least often specified, per technique
CLAIMED = {"WB": ("detection", "washes"),
           "IHC": ("fixation", "permeabilization"),
           "IF": ("detection", "retrieval"),
           "ICC": ("detection", "washes"),
           "FACS": ("primary_incubation", "secondary_incubation")}

rows = list(csv.DictReader(io.open(SRC, encoding="utf-8")))
print("Results 7, the graded order of steps")
print("")
print("A-0156 item 6: every column used as a factor or key, with its values")
for c in ("group", "step", "rule"):
    print("   %-6s %s" % (c, dict(sorted(collections.Counter(x[c] for x in rows).items()))))
dup = [k for k, v in collections.Counter((x["group"], x["step"]) for x in rows).items() if v > 1]
print("   group+step keys appearing more than once: %s" % (dup or "none, so a lookup is unambiguous"))
print("   the histology group is an aggregate and takes no part in the per-technique maxima")
print("")

by_tech = {t: [x for x in rows if x["group"] == t] for t in TECH}
print("A-0104 item 3, first part: v0.4 CLAIMS which step is highest and lowest in each technique")
print("%-6s %-24s %-24s %s" % ("tech", "computed highest", "computed lowest", "agrees with v0.4"))
wrong = []
for t in TECH:
    rs = by_tech[t]
    mx = max(rs, key=lambda x: float(x["pct_specified"]))
    mn = min(rs, key=lambda x: float(x["pct_specified"]))
    ok = (mx["step"], mn["step"]) == CLAIMED[t]
    if not ok:
        wrong.append((t, mx["step"], mn["step"], CLAIMED[t]))
    print("%-6s %-24s %-24s %s" % (t, "%s %s" % (mx["step"], mx["pct_specified"]),
                                   "%s %s" % (mn["step"], mn["pct_specified"]),
                                   "yes" if ok else "NO"))
if wrong:
    print("")
    print("REFUSED: v0.4 names the wrong step for %d techniques; nothing written or registered:"
          % len(wrong))
    for t, gotmx, gotmn, claimed in wrong:
        print("   %-6s computed %s / %s, v0.4 says %s / %s" % (t, gotmx, gotmn, claimed[0], claimed[1]))
    raise SystemExit(1)
print("   all ten agree, so the sentence is right about the steps as well as the percentages")
print("")

step_of = {(x["group"], x["step"]): x for x in rows}
jobs = []
for t in TECH:
    hi, lo = CLAIMED[t]
    for which, st in (("highest", hi), ("lowest", lo)):
        r = step_of[(t, st)]
        jobs.append(("%s_%s_specified" % (t, st), float(r["pct_specified"]), "round 1 percent",
                     "group == %s, step == %s, pct_specified, the %s of the technique's %d steps, "
                     "unweighted over %s protocols where the step applies"
                     % (t, st, which, len(by_tech[t]), r["n_protocols"])))
r = step_of[("IHC", "permeabilization")]
jobs.append(("IHC_permeabilization_not_mentioned", float(r["pct_not_mentioned"]), "round 1 percent",
             "group == IHC, step == permeabilization, pct_not_mentioned, unweighted over %s protocols"
             % r["n_protocols"]))
for t in ("FACS", "WB", "IHC"):
    r = step_of[(t, "primary_incubation")]
    jobs.append(("%s_primary_mentioned_only" % t, float(r["pct_mentioned_only"]), "round 1 percent",
                 "group == %s, step == primary_incubation, pct_mentioned_only: named without its "
                 "parameters, unweighted over %s protocols" % (t, r["n_protocols"])))

text = io.open(MSS, encoding="utf-8").read()
lines = text.split("\n")
start = next(i for i, l in enumerate(lines) if l.strip() == "## Results")
end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if l.startswith("## "))
results = "\n".join(lines[start:end])

print("A-0104 item 3, second part: each figure built from the table and looked for in the export")
missing = []
printed = {}
for key, val, tr, sel in jobs:
    s = REG.fmt(val, tr)
    printed[key] = s
    ok = s in results
    if not ok:
        missing.append((key, s))
    print("   %-38s %-8s %s" % (key, s, "found" if ok else "NOT FOUND"))
if missing:
    print("")
    print("REFUSED: %d figures do not occur in the v0.4 Results section; nothing written or "
          "registered:" % len(missing))
    for key, s in missing:
        print("   %-38s %s" % (key, s))
    raise SystemExit(1)
print("   all %d occur in the export exactly as built" % len(jobs))
print("")

REG.set_deliverable(OUT)
for key, val, tr, sel in jobs:
    REG.emit(val, "results7:%s" % key, source_file=SRC, selector=sel, transform=tr)

body = """Results 7, the graded order of steps. Produced by results7_steps_2026-12-13.py from
step_table_by_technique_2026-12-07.csv, unweighted over the protocols where each step applies; every
number is registered in numbers_register_2026-12-12.csv and occurs in the v0.4 export exactly as
printed here.

| technique | most often specified | least often specified |
| --- | --- | --- |
| Western blot | detection, %s | washes, %s |
| Immunohistochemistry | fixation, %s | permeabilization, %s |
| Immunofluorescence | detection, %s | retrieval, %s |
| Immunocytochemistry | detection, %s | washes, %s |
| Flow cytometry | primary incubation, %s | secondary incubation, %s |

**The step names in that table are computed, not quoted.** Results 7 claims which step is highest and
lowest in each technique, so this script takes the argmax and argmin of pct_specified within each
technique and refuses to write if either disagrees with the step v0.4 names. All ten agree. The
`histology` group is an aggregate of several techniques and takes no part in the comparison.

Most of the gap is silence rather than vague mention: permeabilization is not mentioned at all in %s
of immunohistochemistry protocols.

The incubations are the exception. The primary incubation is named without its parameters in %s of
flow cytometry protocols, %s of western blots and %s of immunohistochemistry protocols.
""" % (printed["WB_detection_specified"], printed["WB_washes_specified"],
       printed["IHC_fixation_specified"], printed["IHC_permeabilization_specified"],
       printed["IF_detection_specified"], printed["IF_retrieval_specified"],
       printed["ICC_detection_specified"], printed["ICC_washes_specified"],
       printed["FACS_primary_incubation_specified"], printed["FACS_secondary_incubation_specified"],
       printed["IHC_permeabilization_not_mentioned"],
       printed["FACS_primary_mentioned_only"], printed["WB_primary_mentioned_only"],
       printed["IHC_primary_mentioned_only"])

with GUARD.open_for_write(OUT) as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
print("registered %d rows for Results 7" % len(jobs))
