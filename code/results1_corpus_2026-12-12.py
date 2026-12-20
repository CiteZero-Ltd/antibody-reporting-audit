# -*- coding: utf-8 -*-
"""Gate A1, first Results batch: Results 1, the corpus paragraph and its table.

Each number is computed here from the hashed stats pack, registered through
register_lib_2026-12-11.py, and then CHECKED against the figure v0.4 prints. A-0104 item 3 says to
reproduce a published counterpart before computing any variant of it, so the script refuses to write
its deliverable if any computed figure disagrees with v0.4's printed form. Wiring a number and
verifying it are therefore the same act here.

Numbers v0.4 marks [S29] come from the September files rather than from the pack. Where this script
cannot compute one from a pack file it says so and registers nothing for it; an unwired number is
reported, never filled in.
"""
import csv, collections, importlib.util, io, os, re

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation", "stats_pack_2026-12-06")
PAPERS = os.path.join(PACK, "papers.csv")
PROTOS = os.path.join(PACK, "protocols.csv")
MSS = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_section_1_corpus_2026-12-12.txt")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-11.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

papers = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
protos = list(csv.DictReader(io.open(PROTOS, encoding="utf-8")))

print("Results 1, the corpus: wiring to the register")
print("")
print("A-0156 item 6: every column used as a factor or key, with its values")
print("   papers.csv rows      %d" % len(papers))
print("   papers.field         %s" % dict(sorted(collections.Counter(r["field"] for r in papers).items())))
print("   protocols.csv rows   %d" % len(protos))
print("   protocols.field      %s" % dict(sorted(collections.Counter(r["field"] for r in protos).items())))
print("   protocols.technique  %s" % dict(sorted(collections.Counter(r["technique"] for r in protos).items())))
print("   papers.journal       %d distinct" % len(set(r["journal"] for r in papers)))
print("")

FIELDS = ["cancer", "immunology", "neuroscience"]
def field_rows(rows, f):
    return [r for r in rows if r["field"] == f]

# ---- the quantities, each computed from a pack file
vals = collections.OrderedDict()
vals["n_papers"] = (len(papers), "integer", PAPERS, "row count")
for f in FIELDS:
    vals["n_papers_%s" % f] = (len(field_rows(papers, f)), "integer", PAPERS, "field == %s" % f)
vals["n_journals"] = (len(set(r["journal"] for r in papers)), "integer", PAPERS, "distinct journal")
vals["n_protocols"] = (len(protos), "integer", PROTOS, "row count")
for f in FIELDS:
    vals["n_protocols_%s" % f] = (len(field_rows(protos, f)), "integer", PROTOS, "field == %s" % f)
vals["n_primaries"] = (sum(int(r["n_primaries"]) for r in papers), "integer", PAPERS,
                       "sum of n_primaries")
for f in FIELDS:
    vals["n_primaries_%s" % f] = (sum(int(r["n_primaries"]) for r in field_rows(papers, f)),
                                  "integer", PAPERS, "sum of n_primaries, field == %s" % f)
vals["n_papers_with_a_primary"] = (sum(1 for r in papers if int(r["n_primaries"]) >= 1),
                                   "integer", PAPERS, "n_primaries >= 1")
for f in FIELDS:
    vals["n_papers_with_a_primary_%s" % f] = (
        sum(1 for r in field_rows(papers, f) if int(r["n_primaries"]) >= 1),
        "integer", PAPERS, "n_primaries >= 1, field == %s" % f)

def wmean(rows, num):
    w = sum(float(r["weight"]) for r in rows)
    return sum(float(r["weight"]) * num(r) for r in rows) / w if w else float("nan")
prim = lambda r: float(r["n_primaries"])
for f in FIELDS:
    vals["mean_primaries_weighted_%s" % f] = (wmean(field_rows(papers, f), prim), "round 1", PAPERS,
                                              "weight-weighted mean of n_primaries, field == %s" % f)
# Two different quantities, and v0.4's "All" cell prints the second. Both are registered, under
# their own ids, because the table's other All cells are pooled totals and a reader will read this
# one as pooled too. Which belongs in the paper is Amit's to say (Q-0064); nothing here changes it.
vals["mean_primaries_weighted_pooled"] = (
    wmean(papers, prim), "round 1", PAPERS,
    "weight-weighted mean of n_primaries over all 1,200 papers, one pooled estimate")
vals["mean_primaries_mean_of_field_means"] = (
    sum(wmean(field_rows(papers, f), prim) for f in FIELDS) / len(FIELDS), "round 1", PAPERS,
    "unweighted mean of the three fields' weight-weighted means, each field counted once")

print("computed, and the printed form the register will carry:")
for k, (v, t, src, sel) in vals.items():
    print("   %-36s %12s   %s" % (k, REG.fmt(v, t), sel))
print("")

# ---- A-0104 item 3: every figure checked against what v0.4 prints, before anything is written
text = io.open(MSS, encoding="utf-8").read()
lines = text.split("\n")
start = next(i for i, l in enumerate(lines) if l.strip() == "## Results")
end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if l.startswith("## "))
results = "\n".join(lines[start:end])
EXPECT = {  # the v0.4 figure each quantity should reproduce, as v0.4 prints it
    "n_papers": "1,200", "n_papers_cancer": "400", "n_papers_immunology": "400",
    "n_papers_neuroscience": "400", "n_journals": "60", "n_protocols": "3,649",
    "n_protocols_cancer": "1,395", "n_protocols_immunology": "1,249",
    "n_protocols_neuroscience": "1,005", "n_primaries": "20,004", "n_primaries_cancer": "7,989",
    "n_primaries_immunology": "7,505", "n_primaries_neuroscience": "4,510",
    "n_papers_with_a_primary": "1,190", "n_papers_with_a_primary_cancer": "398",
    "n_papers_with_a_primary_immunology": "392", "n_papers_with_a_primary_neuroscience": "400",
    "mean_primaries_weighted_cancer": "20.0",
    "mean_primaries_weighted_immunology": "15.3", "mean_primaries_weighted_neuroscience": "10.6",
    "mean_primaries_mean_of_field_means": "15.3",
}
# The pooled mean is deliberately absent from EXPECT: v0.4 does not print it. It is registered and
# reported, and the next line states the gap rather than reconciling it silently.
NOT_IN_V04 = {"mean_primaries_weighted_pooled":
              "v0.4's All cell prints the mean of the three field means, 15.3, not this"}
print("A-0104 item 3: each computed figure against the one v0.4 prints")
bad = []
for k, (v, t, src, sel) in vals.items():
    got = REG.fmt(v, t)
    if k in NOT_IN_V04:
        print("   %-36s computed %-9s %s" % (k, got, NOT_IN_V04[k]))
        continue
    want = EXPECT.get(k)
    mark = "match" if got == want else "DIFFERS"
    if got != want:
        bad.append((k, got, want))
    present = "in the Results text" if want and want in results else "NOT FOUND in the Results text"
    print("   %-36s computed %-9s v0.4 %-9s %-8s %s" % (k, got, want, mark, present))
if bad:
    print("")
    print("REFUSED: %d figures disagree with v0.4 and nothing is written or registered:" % len(bad))
    for k, got, want in bad:
        print("   %-36s computed %s, v0.4 prints %s" % (k, got, want))
    raise SystemExit(1)
print("   all %d checked figures reproduce v0.4 exactly" % (len(vals) - len(NOT_IN_V04)))
print("")

# ---- not wirable from the pack, stated rather than filled in
print("v0.4 numbers in Results 1 that this script does NOT wire, with the reason:")
print("   74.8%, 68.9%, 40.7%  the share of DRAWN papers using antibody staining, marked [S29].")
print("      The pack holds only the 1,200 analysed papers, so the denominator of these three is")
print("      not in it. They need the September screening file (Table F1) as their source, and are")
print("      left unwired rather than recomputed against a different denominator.")
print("   29.0%, 54.9%, 9.0%   flow cytometry's share of protocols, also marked [S29].")
print("      I tried to recompute these from protocols.csv and they do not reproduce: the pack")
print("      gives 29.0%, 60.4% and 8.6% over each field's protocol rows. The source line in v0.4")
print("      says these come from the September files, so the pack is a different protocol set and")
print("      the right fix is to wire them to Table F1, not to replace them with the pack figures.")
print("      Recorded, unwired, and reported.")
print("")

# ---- register and write
REG.set_deliverable(OUT)
printed = {}
for k, (v, t, src, sel) in vals.items():
    printed[k] = REG.emit(v, "results1:%s" % k, source_file=src, selector=sel, transform=t)

P = printed
body = """Results 1, the corpus. Produced by results1_corpus_2026-12-12.py from the hashed stats
pack; every number below is registered in numbers_register_2026-12-11.csv and reproduces the figure
v0.4 prints.

The {n_papers} papers, {n_papers_cancer} per field from {n_journals} journals (design in Methods),
hold {n_protocols} staining protocols and {n_primaries} primary antibodies.

|  | Cancer | Immunology | Neuroscience | All |
| --- | --- | --- | --- | --- |
| Papers | {n_papers_cancer} | {n_papers_immunology} | {n_papers_neuroscience} | {n_papers} |
| Papers with at least one primary antibody | {n_papers_with_a_primary_cancer} | {n_papers_with_a_primary_immunology} | {n_papers_with_a_primary_neuroscience} | {n_papers_with_a_primary} |
| Protocols | {n_protocols_cancer} | {n_protocols_immunology} | {n_protocols_neuroscience} | {n_protocols} |
| Primary antibodies | {n_primaries_cancer} | {n_primaries_immunology} | {n_primaries_neuroscience} | {n_primaries} |
| Primaries per paper (weighted mean) | {mean_primaries_weighted_cancer} | {mean_primaries_weighted_immunology} | {mean_primaries_weighted_neuroscience} | see below |

The All cell of the last row is open. v0.4 prints {mean_primaries_mean_of_field_means}, which is the
unweighted mean of the three fields' weighted means, each field counted once. The pooled
weight-weighted mean over all {n_papers} papers is {mean_primaries_weighted_pooled}. Both are
registered. Every other All cell in this table is a pooled total, so a reader will read this one as
pooled as well; which estimate the paper should print is for Amit to settle.

Not produced here, and still carrying v0.4's [S29] marker: the share of drawn papers that used
antibody staining in each field, and flow cytometry's share of protocols by field. The first has the
screened draw as its denominator, which is not in this pack. The second does not reproduce from the
pack's protocol rows, which is consistent with v0.4 taking it from the September files; it is left
pointing at Table F1 rather than replaced.
""".format(**P)

with GUARD.open_for_write(OUT) as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
print("registered %d rows for Results 1" % len(vals))
