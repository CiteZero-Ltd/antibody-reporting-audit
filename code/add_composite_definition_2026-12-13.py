# -*- coding: utf-8 -*-
"""A-0169 item 4: state the composite definition of fully_reproducible, from the builder's code.

The re-read session is holding four wash rows because "fully reproducible" is a composite and it
would rather be told the definition than infer it. A-0169 item 4 asks which predicate on
antibodies.csv and which on steps.csv. The answer begins with a correction: **it is neither**. The
composite is not a join of those two files. Both halves are computed in one pass over the normalised
records by `build_paper_level_kit_2026-12-07.py`, and antibodies.csv and steps.csv are exports of
the same scoring rather than its inputs.

The definition, read from that script:

    fully_reproducible[variant] = allid AND ok[variant]

    allid       the paper has at least one primary antibody, and EVERY primary's
                NK.antibody_identification_level() is in RESOLVING. A primary is a row with
                reagent_class "antibody" and role "primary" (the default). A paper with no primary
                is not scored at all, which is why 10 of the 1,200 carry a blank.

    ok[variant] over every application with at least one scored slot, with
                o = 2 if the slot is specified, 1 if only described, 0 otherwise:
                  washes slot   base: o >= 1   washspec: o == 2   washfree: slot excluded entirely
                  every other slot, essential for that technique and prep: o == 2
                  every other slot, not essential:                          o != 1

The last line is worth Amit's eye and is flagged first, as item 4 directs. For a slot that is not
essential, **0 passes and 1 fails**: a paper that never mentions the step passes, and a paper that
mentions it without conditions fails. That is an asymmetry a reader of the Methods wording
("identifies every primary and has all protocols complete") would not predict.

The conjunction itself is confirmed on data, not taken from the code alone: in
stats_pack_2026-12-06/papers.csv, fully_reproducible_september equals identifies_every_primary AND
all_protocols_complete_september in 1,190 of 1,190 scored papers, 0 disagreements, and the same holds
for the all_steps pair. That check is re-run here and the write is refused if it ever stops holding.

Refuses unless exactly 16 rows name the quantity, and unless none of them already carries the clause.
"""
import csv, importlib.util, io, os

HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = os.path.abspath(os.path.join(HERE, "..", ".."))
FR = os.path.join(SHARE, "FROM_RAMI")
REGISTER = os.path.join(FR, "12_manuscript", "numbers_register_2026-12-12.csv")
PAPERS = os.path.join(FR, "11_manual_check", "validation", "stats_pack_2026-12-06", "papers.csv")
EXPECT = 16
Y = {"1", "1.0", "True", "true"}

def refuse(m):
    raise SystemExit("REFUSED: %s" % m)

# the conjunction, re-checked on data before anything is written
P = list(csv.DictReader(io.open(PAPERS, encoding="utf-8")))
pairs = [("fully_reproducible_september", "all_protocols_complete_september"),
         ("fully_reproducible_all_steps", "all_protocols_complete_all_steps")]
checked = 0
for comp, prot in pairs:
    ok = bad = 0
    for r in P:
        if r[comp] == "" or r["identifies_every_primary"] == "" or r[prot] == "":
            continue
        want = (r["identifies_every_primary"] in Y) and (r[prot] in Y)
        ok += (want == (r[comp] in Y)); bad += (want != (r[comp] in Y))
    print("%-32s == identifies_every_primary AND %-34s : %d agree, %d disagree"
          % (comp, prot, ok, bad))
    if bad:
        refuse("the conjunction does not hold for %s; the clause would be wrong" % comp)
    checked = ok
if checked != 1190:
    refuse("expected 1,190 scored papers, checked %d" % checked)

CLAUSE = (
 "composite definition, from build_paper_level_kit_2026-12-07.py, NOT from a join of "
 "antibodies.csv with steps.csv - both halves are computed in one pass over the normalised records "
 "and those two CSVs are exports of the same scoring, not its inputs. "
 "fully_reproducible[variant] = allid AND ok[variant]. "
 "allid: the paper has at least one primary antibody (reagent_class antibody, role primary, the "
 "default) and EVERY primary's NK.antibody_identification_level() is in RESOLVING; a paper with no "
 "primary is not scored, which is why 10 of the 1,200 are blank. "
 "ok[variant]: over every application holding at least one scored slot, with o = 2 specified, "
 "1 described only, 0 otherwise - the washes slot passes on o >= 1 for base, o == 2 for washspec, "
 "and is excluded entirely for washfree; every other slot passes on o == 2 where that slot is "
 "essential for the technique and prep, and on o != 1 where it is not. "
 "Note the asymmetry on a non-essential slot: 0 passes and 1 fails, so a paper that never mentions "
 "the step passes where one that mentions it without conditions fails. "
 "The conjunction is verified on data in add_composite_definition_2026-12-13.py: in "
 "stats_pack_2026-12-06/papers.csv it holds for 1,190 of 1,190 scored papers, 0 disagreements, "
 "for both the september and the all_steps pair")

with io.open(REGISTER, encoding="utf-8") as f:
    rd = csv.DictReader(f); cols = list(rd.fieldnames); rows = list(rd)
targets = [r for r in rows if "fully_reproducible" in r["selector"]]
print("")
print("rows naming fully_reproducible: %d" % len(targets))
if len(targets) != EXPECT:
    refuse("expected %d rows, found %d" % (EXPECT, len(targets)))
if any("composite definition" in r["source_recipe"] for r in targets):
    refuse("the clause is already present; this has been applied before")

before = [dict(r) for r in rows]
set_n = app_n = 0
for r in rows:
    if "fully_reproducible" not in r["selector"]:
        continue
    if r["source_recipe"]:
        r["source_recipe"] = r["source_recipe"].rstrip(" ;") + "; " + CLAUSE
        app_n += 1
    else:
        r["source_recipe"] = CLAUSE
        set_n += 1
print("recipes set where empty: %d; appended to an existing recipe: %d" % (set_n, app_n))
if set_n + app_n != EXPECT:
    refuse("touched %d rows, expected %d" % (set_n + app_n, EXPECT))
for a, b in zip(before, rows):
    for c in cols:
        if c == "source_recipe":
            continue
        if a[c] != b[c]:
            refuse("field %s changed at %r" % (c, a["location"]))

spec = importlib.util.spec_from_file_location("wg_comp", os.path.join(HERE, "write_guard_2026-12-11.py"))
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
with g.open_for_write(REGISTER, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, cols); w.writeheader()
    for r in rows:
        w.writerow(r)

back = list(csv.DictReader(io.open(REGISTER, encoding="utf-8")))
print("")
print("register: %d rows; rows carrying the composite definition: %d; rows with any recipe: %d"
      % (len(back), sum(1 for r in back if "composite definition" in r["source_recipe"]),
         sum(1 for r in back if r["source_recipe"])))
wash = [r for r in back if "wash_range_reproducible" in r["location"]]
print("the four wash rows the re-read session is holding: %d, all now carrying it: %s"
      % (len(wash), all("composite definition" in r["source_recipe"] for r in wash)))
