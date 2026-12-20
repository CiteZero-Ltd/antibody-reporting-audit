# -*- coding: utf-8 -*-
"""Name the draw's call shape too, which revision a left out.

Revision a added the generator and the two orderings to the 24 bootstrap-end selectors. The re-read
session then tried to reproduce the published ends with that same generator in three other call
shapes, randrange, choices and randint, and none reproduced them: the closest was 0.17 points out.
So the generator's name and the orderings are necessary and not sufficient; the call shape is part
of the recipe, and a reader given only revision a's clause would land where they did.

This replaces that clause with one that names the call shape as well and points at the replay script,
which is hashed and is the recipe in full. Revision a is hashed and byte-unchanged.
"""
import csv, importlib.util, io, os

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
HERE = os.path.dirname(os.path.abspath(__file__))
REGISTER = os.path.join(SHARE, "FROM_RAMI", "12_manuscript", "numbers_register_2026-12-12.csv")
OLD = ("; generator python random.Random, strata visited in sorted order, each stratum's clusters "
       "in the order of stats_pack_2026-12-06/papers.csv; replay checked by "
       "replay_kit_bootstrap_2026-12-12.py, all 24 ends exact to four decimals")
NEW = ("; replayable from the seed with random.Random.choice called once per cluster over that "
       "stratum's own list, strata visited in sorted order and each stratum's clusters in the order "
       "of stats_pack_2026-12-06/papers.csv; the call shape matters, three other shapes of the same "
       "generator do not reproduce these ends; the recipe in full is "
       "replay_kit_bootstrap_2026-12-12.py, which reproduces all 24 ends to four decimals")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-12b.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

rows = list(csv.DictReader(io.open(REGISTER, encoding="utf-8")))
targets = [r for r in rows if OLD in r["selector"]]
if len(targets) != 24:
    raise SystemExit("REFUSED: expected 24 rows carrying revision a's clause, found %d. Nothing "
                     "written." % len(targets))
for r in targets:
    r["selector"] = r["selector"].replace(OLD, NEW)
print("rows amended: %d" % len(targets))
print("after:  %s" % targets[0]["selector"])

with GUARD.open_for_write(REGISTER, "w", newline="") as f:
    w = csv.DictWriter(f, REG.COLS)
    w.writeheader()
    w.writerows(rows)

check = list(csv.DictReader(io.open(REGISTER, encoding="utf-8")))
print("")
print("after writing: %d rows, %d naming the call shape, %d still on revision a's clause"
      % (len(check), sum(1 for r in check if NEW in r["selector"]),
         sum(1 for r in check if OLD in r["selector"])))
if len(check) != len(rows):
    raise SystemExit("REFUSED after writing: row count changed.")
