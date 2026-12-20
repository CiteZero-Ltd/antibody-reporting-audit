# -*- coding: utf-8 -*-
"""Gate A1, second Results batch: the paper-level columns of the Results 2 completeness table.

What this wires: the three paper-level quantities v0.4's table prints with intervals, for all four
field rows, plus the wash range quoted under the table. Each is read from the hashed paper-level kit
and registered through register_lib_2026-12-11.py.

How it checks itself, A-0104 item 3. It does not hold a list of expected figures. It builds each
cell string from the values it just read, in v0.4's own printed form, and requires that string to
occur in the Results section of the v0.4 export. A figure that does not reproduce is therefore not a
mismatch against something I typed; it is a cell the export does not contain. Nothing is written or
registered unless every cell is found.

What it does NOT wire, and why, is printed at the end rather than approximated.
"""
import csv, collections, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation", "scoring",
                   "paper_level_kit_2026-12-07.csv")
MSS = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_section_2_completeness_2026-12-12.txt")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-11.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

rows = list(csv.DictReader(io.open(KIT, encoding="utf-8")))
print("Results 2, the completeness table: wiring the paper-level columns")
print("")
print("A-0156 item 6: every column used as a factor or key, with its values")
for col in ("quantity", "field", "estimator", "definition", "weighted", "reps", "seed"):
    print("   %-10s %s" % (col, dict(sorted(collections.Counter(r[col] for r in rows).items()))))
print("")

FIELDS = ["balanced", "cancer", "immunology", "neuroscience"]
WIRED = ["identifies_every_primary", "all_protocols_complete", "fully_reproducible"]
WASH = ["fully_reproducible_washspec", "fully_reproducible_washfree"]
kit = {(r["quantity"], r["field"]): r for r in rows}
for q in WIRED + WASH:
    for f in FIELDS:
        if (q, f) not in kit:
            raise SystemExit("REFUSED: the kit has no row for %s / %s." % (q, f))

text = io.open(MSS, encoding="utf-8").read()
lines = text.split("\n")
start = next(i for i, l in enumerate(lines) if l.strip() == "## Results")
end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if l.startswith("## "))
results = "\n".join(lines[start:end])

def cell(r):
    """v0.4's printed form for one estimate: value, then its interval in escaped brackets with an
    en dash. Built from the file's own numbers, never typed."""
    return "%.1f \\[%.1f\u2013%.1f\\]" % (float(r["value"]), float(r["ci_low"]), float(r["ci_high"]))

print("A-0104 item 3: each cell built from the kit and looked for in the v0.4 Results section")
missing = []
for q in WIRED:
    for f in FIELDS:
        c = cell(kit[(q, f)])
        ok = c in results
        if not ok:
            missing.append((q, f, c))
        print("   %-26s %-13s %-24s %s" % (q, f, c.replace("\\", ""), "found" if ok else "NOT FOUND"))
ranges = {}
for f in ("balanced", "cancer"):
    lo = float(kit[("fully_reproducible_washspec", f)]["value"])
    hi = float(kit[("fully_reproducible_washfree", f)]["value"])
    s = "%.1f\u2013%.1f%%" % (lo, hi)
    ranges[f] = (lo, hi, s)
    ok = s in results
    if not ok:
        missing.append(("wash range", f, s))
    print("   %-26s %-13s %-24s %s" % ("wash range, reproducible", f, s, "found" if ok else "NOT FOUND"))
if missing:
    print("")
    print("REFUSED: %d cells do not occur in the v0.4 Results section; nothing written or "
          "registered:" % len(missing))
    for q, f, c in missing:
        print("   %-26s %-13s %s" % (q, f, c))
    raise SystemExit(1)
print("   every cell above occurs in the export exactly as built")
print("")

# ---- one figure in the prose that is not the table's
cancer = kit[("all_protocols_complete", "cancer")]
sep, cur = float(cancer["september_value"]), float(cancer["value"])
print("a figure in the Results 2 prose that is NOT the current estimate:")
print("   the prose says cancer reports every protocol completely in %.1f%% of papers" % sep)
print("   the table in the same section prints %.1f%% [%.1f-%.1f]"
      % (cur, float(cancer["ci_low"]), float(cancer["ci_high"])))
print("   the kit's own september_value for that cell is %.4f and its current value is %.4f,"
      % (sep, cur))
print("   so the prose carries SEPTEMBER's figure with no [S29] marker while the table carries the")
print("   current one. Flagged for Amit, not changed here.")
print("   '%.1f%%' occurs in the Results section: %s" % (sep, "%.1f%%" % sep in results))
print("")

# ---- register and write
REG.set_deliverable(OUT)
P = {}
for q in WIRED:
    for f in FIELDS:
        r = kit[(q, f)]
        base = "results2:%s_%s" % (q, f)
        sel = ("quantity == %s and field == %s, per-paper, weighted, %s replicates, seed %s"
               % (q, f, r["reps"], r["seed"]))
        P[base] = REG.emit(float(r["value"]), base, source_file=KIT, selector=sel,
                           transform="round 1")
        P[base + "_lo"] = REG.emit(float(r["ci_low"]), base + "_ci_low", source_file=KIT,
                                   selector=sel + ", bootstrap lower end", transform="round 1")
        P[base + "_hi"] = REG.emit(float(r["ci_high"]), base + "_ci_high", source_file=KIT,
                                   selector=sel + ", bootstrap upper end", transform="round 1")
for f in ("balanced", "cancer"):
    lo, hi, _s = ranges[f]
    P["wash_lo_%s" % f] = REG.emit(lo, "results2:wash_range_reproducible_low_%s" % f,
                                   source_file=KIT,
                                   selector="fully_reproducible_washspec, field == %s" % f,
                                   transform="round 1 percent")
    P["wash_hi_%s" % f] = REG.emit(hi, "results2:wash_range_reproducible_high_%s" % f,
                                   source_file=KIT,
                                   selector="fully_reproducible_washfree, field == %s" % f,
                                   transform="round 1 percent")

def line(q, label):
    cells = " | ".join(cell(kit[(q, f)]).replace("\\", "") for f in FIELDS)
    return "| %s | %s |" % (label, cells)

body = """Results 2, the paper-level columns. Produced by results2_completeness_2026-12-12.py from
paper_level_kit_2026-12-07.csv; every number is registered in numbers_register_2026-12-11.csv and
occurs in the v0.4 export exactly as printed here.

Percentages, weighted, with 95%% intervals from the stratified cluster bootstrap
(%s replicates, seed %s).

|  | All fields | Cancer | Immunology | Neuroscience |
| --- | --- | --- | --- | --- |
%s
%s
%s

The wash range for fully reproducible papers is %s across all fields and %s in cancer: the lower end
scores washes as a step that must be specified, the upper end does not score them at all.

One figure in the section's prose is not the estimate in its table. The prose gives cancer's share of
papers reporting every protocol completely as %.1f%%, which is the kit's September value for that
cell; the table prints the current %.1f%%. The prose figure carries no [S29] marker. Left as it is in
the draft and reported.

Not wired here: the steps-described and steps-specified columns, which are per protocol rather than
per paper and are not in this kit file (its two steps_specified rows are per-paper and give 49.5 and
49.1 for all fields, not the table's 50.5), and the antibody-level identification and dilution
columns. Their source is paper_weighted_measures.csv, which carries no interval columns, so wiring
them needs the bootstrap output that produced the intervals. Next batch.
""" % (kit[("fully_reproducible", "balanced")]["reps"],
       kit[("fully_reproducible", "balanced")]["seed"],
       line("identifies_every_primary", "Papers: all primaries identified"),
       line("all_protocols_complete", "Papers: all protocols complete"),
       line("fully_reproducible", "Papers: fully reproducible"),
       ranges["balanced"][2], ranges["cancer"][2], sep, cur)

with GUARD.open_for_write(OUT) as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
print("registered %d rows for Results 2" % len(P))
