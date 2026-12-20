# -*- coding: utf-8 -*-
"""Gate A1, fourth Results batch: Results 3, how the failures are distributed across papers.

Six figures, each read from the distribution rows of paper_weighted_measures.csv, registered, and
checked against the v0.4 Results section in the export's own printed form. No expected figure is
typed: each string is built from the file.

The trap in this source, stated because it cost a check to find. Every distribution quantity appears
TWICE, once with weighted = no and once with weighted = yes, and the two differ: the balanced
share_100pct is 40.35 unweighted and 41.21 weighted, the immunology median 50.0 and 57.89. Nothing
but the `weighted` column separates them. v0.4's own embedded-content note says "level =
distribution, weighted", and all six figures reproduce from the weighted rows; this script therefore
filters on weighted == yes and REFUSES if a requested figure has no weighted row, rather than taking
whichever row it meets first.

These rows carry no interval: the file has no ci columns and no bootstrap produced them, so each
selector says the figure is a weighted share or median over the 1,190 papers with antibodies and
nothing more is claimed for it.
"""
import collections, csv, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation", "scoring",
                   "paper_weighted_measures.csv")
MSS = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_section_3_distribution_2026-12-13.txt")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-12b.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

WANTED = [
    ("identify_every_antibody_share", "all_primaries_identified_perpaper", "balanced",
     "share_100pct", "papers identifying every antibody"),
    ("identify_no_antibody_share", "all_primaries_identified_perpaper", "balanced",
     "share_0pct", "papers identifying none"),
    ("specify_every_step_share", "steps_specified_inherited", "balanced",
     "share_100pct", "papers specifying every step"),
    ("specify_no_step_share", "steps_specified_inherited", "balanced",
     "share_0pct", "papers specifying none"),
    ("immunology_identify_none_share", "all_primaries_identified_perpaper", "immunology",
     "share_0pct", "immunology papers identifying none"),
    ("immunology_median_identified", "all_primaries_identified_perpaper", "immunology",
     "median", "the median immunology paper's share identified"),
]

rows = list(csv.DictReader(io.open(SRC, encoding="utf-8")))
dist = [r for r in rows if r["level"] == "distribution"]
print("Results 3, the distribution across papers")
print("")
print("A-0156 item 6: every column used as a factor or key, over the distribution rows")
for col in ("quantity", "field", "estimator", "weighted", "n", "script"):
    print("   %-10s %s" % (col, dict(sorted(collections.Counter(r[col] for r in dist).items()))))
print("")
dup = collections.Counter((r["quantity"], r["field"], r["estimator"]) for r in dist)
print("distribution keys appearing more than once, which is why `weighted` must be filtered: %d of %d"
      % (sum(1 for v in dup.values() if v > 1), len(dup)))
print("")

idx = {}
for r in dist:
    if r["weighted"] == "yes":
        idx[(r["quantity"], r["field"], r["estimator"])] = r
vals = collections.OrderedDict()
for key, q, f, e, label in WANTED:
    if (q, f, e) not in idx:
        raise SystemExit("REFUSED: no weighted distribution row for %s / %s / %s. Nothing written."
                         % (q, f, e))
    vals[key] = (idx[(q, f, e)], label)

text = io.open(MSS, encoding="utf-8").read()
lines = text.split("\n")
start = next(i for i, l in enumerate(lines) if l.strip() == "## Results")
end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if l.startswith("## "))
results = "\n".join(lines[start:end])

print("A-0104 item 3: each figure built from the weighted row and looked for in the v0.4 Results")
missing = []
printed = {}
for key, (r, label) in vals.items():
    s = REG.fmt(float(r["value"]), "round 1 percent")
    printed[key] = s
    ok = s in results
    if not ok:
        missing.append((key, s))
    unw = [x for x in dist if (x["quantity"], x["field"], x["estimator"])
           == (r["quantity"], r["field"], r["estimator"]) and x["weighted"] == "no"]
    other = REG.fmt(float(unw[0]["value"]), "round 1 percent") if unw else "none"
    print("   %-32s weighted %-7s unweighted %-7s %s"
          % (key, s, other, "found" if ok else "NOT FOUND"))
if missing:
    print("")
    print("REFUSED: %d figures do not occur in the v0.4 Results section; nothing written or "
          "registered:" % len(missing))
    for key, s in missing:
        print("   %-32s %s" % (key, s))
    raise SystemExit(1)
print("   all %d occur in the export exactly as built" % len(vals))
print("")

print("v0.4 numbers in Results 3 that this script does NOT wire, with the reason:")
print("   36.4%  September's primary set, which v0.4's own note marks [S29] and sends to the")
print("      supplement: it counts the six papers with no antibodies as successes, so it is a")
print("      different denominator from the kit's 1,190 and is not recomputed here.")
print("")

REG.set_deliverable(OUT)
n = 0
for key, (r, label) in vals.items():
    sel = ("quantity == %s, field == %s, estimator == %s, level == distribution, weighted == yes, "
           "over the %s papers with antibodies; no interval is published for this figure and none "
           "is claimed" % (r["quantity"], r["field"], r["estimator"], r["n"]))
    REG.emit(float(r["value"]), "results3:%s" % key, source_file=SRC, selector=sel,
             transform="round 1 percent")
    n += 1

body = """Results 3, how the failures are distributed across papers. Produced by
results3_distribution_2026-12-13.py from the distribution rows of paper_weighted_measures.csv, all
weighted, over the %s papers with antibodies; every number is registered in
numbers_register_2026-12-12.csv and occurs in the v0.4 export exactly as printed here.

| | share |
| --- | --- |
| Papers identifying every antibody | %s |
| Papers identifying none | %s |
| Papers specifying every step | %s |
| Papers specifying none | %s |
| Immunology papers identifying none | %s |
| Median share identified, immunology | %s |

One caution for anyone reading this source directly. Every distribution quantity in it appears twice,
once unweighted and once weighted, and only the `weighted` column tells them apart. The two differ:
the share of papers identifying every antibody is %s weighted and %s unweighted, and the median
immunology paper is %s weighted against %s unweighted. v0.4's embedded-content note specifies the
weighted rows, all six figures reproduce from them, and this script refuses to run if a figure has no
weighted row.

Not produced here: September's 36.4%%, which v0.4 marks [S29] and sends to the supplement. It counts
the six papers with no antibodies as successes, so its denominator is not the kit's %s.
""" % (vals["identify_every_antibody_share"][0]["n"],
       printed["identify_every_antibody_share"], printed["identify_no_antibody_share"],
       printed["specify_every_step_share"], printed["specify_no_step_share"],
       printed["immunology_identify_none_share"], printed["immunology_median_identified"],
       printed["identify_every_antibody_share"],
       REG.fmt(float([x for x in dist if x["quantity"] == "all_primaries_identified_perpaper"
                      and x["field"] == "balanced" and x["estimator"] == "share_100pct"
                      and x["weighted"] == "no"][0]["value"]), "round 1 percent"),
       printed["immunology_median_identified"],
       REG.fmt(float([x for x in dist if x["quantity"] == "all_primaries_identified_perpaper"
                      and x["field"] == "immunology" and x["estimator"] == "median"
                      and x["weighted"] == "no"][0]["value"]), "round 1 percent"),
       vals["identify_every_antibody_share"][0]["n"])

with GUARD.open_for_write(OUT) as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
print("registered %d rows for Results 3" % n)
