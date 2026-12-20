# -*- coding: utf-8 -*-
"""Add the three facts that make a bootstrap interval end replayable to its register rows.

replay_kit_bootstrap_2026-12-12.py established that all 24 of the kit's interval ends reproduce to
four decimals from the seed alone, given the generator and two orderings: Python's random.Random,
the strata visited in sorted order, and each stratum's papers in the order of the pack's papers.csv.
A seed alone is not enough across implementations, which is why the re-read session's own code
landed within 0.37 points rather than exactly; with those three facts stated, the row is
recomputable in the full sense the column claims.

So the rows need three facts in the selector, not a published file of draws. This script adds them
to the rows already written. It refuses unless it finds exactly the 24 it expects, changes nothing
else in any row, and prints one row before and after.
"""
import csv, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
REGISTER = os.path.join(SHARE, "FROM_RAMI", "12_manuscript", "numbers_register_2026-12-12.csv")
ADD = ("; generator python random.Random, strata visited in sorted order, each stratum's clusters "
       "in the order of stats_pack_2026-12-06/papers.csv; replay checked by "
       "replay_kit_bootstrap_2026-12-12.py, all 24 ends exact to four decimals")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-12b.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

rows = list(csv.DictReader(io.open(REGISTER, encoding="utf-8")))
targets = [r for r in rows if "bootstrap lower end" in r["selector"]
           or "bootstrap upper end" in r["selector"]]
if len(targets) != 24:
    raise SystemExit("REFUSED: expected 24 bootstrap-end rows, found %d. Nothing written."
                     % len(targets))
if any(ADD in r["selector"] for r in targets):
    raise SystemExit("REFUSED: at least one row already carries the provenance. Nothing written.")

before = targets[0]["selector"]
for r in targets:
    r["selector"] = r["selector"] + ADD
print("rows amended: %d" % len(targets))
print("")
print("before: %s" % before)
print("after:  %s" % targets[0]["selector"])

with GUARD.open_for_write(REGISTER, "w", newline="") as f:
    w = csv.DictWriter(f, REG.COLS)
    w.writeheader()
    w.writerows(rows)

check = list(csv.DictReader(io.open(REGISTER, encoding="utf-8")))
print("")
print("after writing: %d rows, %d carrying the replay provenance"
      % (len(check), sum(1 for r in check if ADD in r["selector"])))
if len(check) != len(rows):
    raise SystemExit("REFUSED after writing: row count changed.")
