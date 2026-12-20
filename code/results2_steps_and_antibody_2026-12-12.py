# -*- coding: utf-8 -*-
"""Gate A1, third Results batch: the steps and antibody-level columns of the Results 2 table.

Six column mappings, four field rows each, estimate and both interval ends: 72 rows. Every cell is
read from paper_weighted_measures_ci_2026-12-04.csv, which carries the intervals the paper-level kit
does not, and each is looked for in the v0.4 Results section in the export's own printed form. No
expected figure is typed here.

Two cautions this script enforces rather than mentions.

The same file also carries paper-level quantities, and those are the SUPERSEDED September figures:
its all_primaries_identified for cancer is 45.27, where v0.4 prints 50.8 from the 7 December kit
after the secondary-incubation rule was settled. So the script refuses to touch any quantity already
wired from the kit, and the refusal is a hard stop rather than a filter, because reaching into this
file for a paper-level number is exactly the mistake its presence invites.

And the kit's bootstrap was shown this afternoon to replay exactly from its seed, call shape and
orderings. THIS file's bootstrap comes from a different script, build_bootstrap_ci.py, and no replay
of it has been done. Its rows therefore get the reps, the seed and the producing script, and a clause
saying in terms that the replay is not yet verified for this file. Claiming the kit's provenance for
these rows would be the over-claim the register exists to prevent.
"""
import csv, collections, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation", "scoring",
                   "paper_weighted_measures_ci_2026-12-04.csv")
MSS = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_section_2_steps_and_antibody_2026-12-12.txt")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-12b.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

FIELDS = ["balanced", "cancer", "immunology", "neuroscience"]
# the six columns of v0.4's table this file supports, each pinned by quantity, estimator, definition
COLUMNS = [
    ("steps_described_per_protocol", "steps_described", "per-protocol mean", "inherited",
     "Steps described (per protocol)"),
    ("steps_specified_per_protocol", "steps_specified", "per-protocol mean", "inherited",
     "Steps specified (per protocol)"),
    ("identified_per_antibody", "resolving_identifier", "pooled", "n/a",
     "Antibody identified, per antibody"),
    ("identified_per_paper", "resolving_identifier", "per-paper mean", "n/a",
     "Antibody identified, per paper"),
    ("dilution_per_antibody", "stated_dilution_counted", "pooled", "n/a",
     "Dilution stated, per antibody"),
    ("dilution_per_paper", "stated_dilution_counted", "per-paper mean", "n/a",
     "Dilution stated, per paper"),
]
# wired from paper_level_kit_2026-12-07.csv at 15:56; this file's copies are the September ones
FROM_THE_KIT = {"all_primaries_identified", "all_protocols_complete", "fully_reproducible",
                "all_protocols_complete_washspec", "all_protocols_complete_washfree",
                "fully_reproducible_washspec", "fully_reproducible_washfree"}

rows = list(csv.DictReader(io.open(SRC, encoding="utf-8")))
print("Results 2, the steps and antibody-level columns")
print("")
print("A-0156 item 6: every column used as a factor or key, with its values")
for col in ("quantity", "field", "estimator", "definition", "weighted", "reps", "seed", "script"):
    print("   %-10s %s" % (col, dict(sorted(collections.Counter(r[col] for r in rows).items()))))
print("")

if any(q in FROM_THE_KIT for _k, q, _e, _d, _l in COLUMNS):
    raise SystemExit("REFUSED: a requested column is one already wired from the 7 December kit; "
                     "this file's copy of it is the superseded September figure. Nothing written.")
print("refusing to read these quantities from this file, already wired from the 7 December kit:")
print("   %s" % ", ".join(sorted(FROM_THE_KIT)))
ex = [r for r in rows if r["quantity"] == "all_primaries_identified" and r["field"] == "cancer"]
if ex:
    print("   for instance its all_primaries_identified, cancer = %s, where v0.4 prints 50.8"
          % round(float(ex[0]["value"]), 2))
print("")

idx = {(r["quantity"], r["estimator"], r["definition"], r["field"]): r for r in rows}
for key, q, e, d, label in COLUMNS:
    for f in FIELDS:
        if (q, e, d, f) not in idx:
            raise SystemExit("REFUSED: no row for %s / %s / %s / %s." % (q, e, d, f))

text = io.open(MSS, encoding="utf-8").read()
lines = text.split("\n")
start = next(i for i, l in enumerate(lines) if l.strip() == "## Results")
end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if l.startswith("## "))
results = "\n".join(lines[start:end])

def cell(r):
    return "%.1f \\[%.1f\u2013%.1f\\]" % (float(r["value"]), float(r["ci_low"]), float(r["ci_high"]))

print("A-0104 item 3: each cell built from the file and looked for in the v0.4 Results section")
missing = []
for key, q, e, d, label in COLUMNS:
    for f in FIELDS:
        r = idx[(q, e, d, f)]
        c = cell(r)
        ok = c in results
        if not ok:
            missing.append((key, f, c))
        print("   %-30s %-13s %-24s %s" % (key, f, c.replace("\\", ""),
                                           "found" if ok else "NOT FOUND"))
if missing:
    print("")
    print("REFUSED: %d cells do not occur in the v0.4 Results section; nothing written or "
          "registered:" % len(missing))
    for key, f, c in missing:
        print("   %-30s %-13s %s" % (key, f, c))
    raise SystemExit(1)
print("   every cell above occurs in the export exactly as built")
print("")

NOTE = ("; from a precomputed interval table, %s replicates, seed %s, built by %s; the replay check "
        "done this afternoon for paper_level_kit_2026-12-07.csv has NOT been done for this file, so "
        "these ends are traceable to the table and not yet reproduced from the seed"
        % (rows[0]["reps"], rows[0]["seed"], rows[0]["script"]))

REG.set_deliverable(OUT)
P = {}
n = 0
for key, q, e, d, label in COLUMNS:
    for f in FIELDS:
        r = idx[(q, e, d, f)]
        sel = "quantity == %s, estimator == %s, definition == %s, field == %s" % (q, e, d, f)
        base = "results2:%s_%s" % (key, f)
        P[(key, f)] = REG.emit(float(r["value"]), base, source_file=SRC, selector=sel,
                               transform="round 1")
        REG.emit(float(r["ci_low"]), base + "_ci_low", source_file=SRC,
                 selector=sel + ", bootstrap lower end" + NOTE, transform="round 1")
        REG.emit(float(r["ci_high"]), base + "_ci_high", source_file=SRC,
                 selector=sel + ", bootstrap upper end" + NOTE, transform="round 1")
        n += 3

table = ["|  | All fields | Cancer | Immunology | Neuroscience |",
         "| --- | --- | --- | --- | --- |"]
for key, q, e, d, label in COLUMNS:
    table.append("| %s | %s |" % (label, " | ".join(
        cell(idx[(q, e, d, f)]).replace("\\", "") for f in FIELDS)))

body = """Results 2, the steps and antibody-level columns. Produced by
results2_steps_and_antibody_2026-12-12.py from paper_weighted_measures_ci_2026-12-04.csv; every
number is registered in numbers_register_2026-12-12.csv and occurs in the v0.4 export exactly as
printed here.

Percentages, weighted, with 95%% intervals from the stratified cluster bootstrap (%s replicates,
seed %s), built by %s. Steps are per protocol with inherited evidence; antibody identification and
dilution are given both pooled over antibodies and as a per-paper mean, which are the two columns
v0.4's table prints for each.

%s

Two things stated rather than left to be discovered.

The same source file also holds the paper-level quantities, and its copies of them are the
SUPERSEDED September figures: its all_primaries_identified for cancer is %s where v0.4 prints 50.8,
which comes from paper_level_kit_2026-12-07.csv after the secondary-incubation rule was settled.
This script refuses to read any of those quantities from this file, and the refusal is a hard stop.

The replay check that reproduced the kit's 24 interval ends from their seed has NOT been done for
this file's bootstrap, which a different script produced. These 48 interval ends are therefore
traceable to a precomputed table and not yet reproduced from the seed, and each row's selector says
so in those words.
""" % (rows[0]["reps"], rows[0]["seed"], rows[0]["script"],
       "\n".join(table), round(float(ex[0]["value"]), 2) if ex else "not present")

with GUARD.open_for_write(OUT) as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
print("registered %d rows for the steps and antibody-level columns" % n)
