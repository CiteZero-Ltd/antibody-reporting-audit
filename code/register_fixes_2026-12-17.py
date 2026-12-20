# -*- coding: utf-8 -*-
"""A-0205 item 4: withdraw design:papers_drawn, and re-emit the seed ungrouped.

Both rows move to register_withdrawn_2026-12-16.csv with a reason and a superseded_by pointer, as
the withdrawal convention requires, and the register is rewritten without them. Neither row is
renamed. The seed is then re-emitted with transform "round 0", which formats through %.0f and so
does not group digits. Values reach disk before any exit.
"""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REGP = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WD = os.path.join(ROOT, "12_manuscript", "register_withdrawn_2026-12-16.csv")
META = os.path.join(ROOT, "11_manual_check", "validation", "scoring", "_bootstrap_meta.json")
WORK = os.path.expanduser("~/b15/register_fixes_values_2026-12-17.txt")

rows = REG.rows(REGP)
by_loc = {r["location"]: r for r in rows}
DRAWN = [k for k in by_loc if k.endswith(":design:papers_drawn")]
SEED = [k for k in by_loc if k.endswith(":estimation:bootstrap_seed")]
READ = [k for k in by_loc if k.endswith(":screening:papers_read_all")]
io.open(WORK, "w", encoding="utf-8").write(
    "register rows %d\ndrawn %s\nseed %s\nread %s\n" % (len(rows), DRAWN, SEED, READ))
print("working values: %s" % WORK)
if len(DRAWN) != 1 or len(SEED) != 1 or len(READ) != 1:
    raise SystemExit("REFUSED: found %d drawn, %d seed, %d read rows, expected one each; values in %s"
                     % (len(DRAWN), len(SEED), len(READ), WORK))
drawn, seed, read = by_loc[DRAWN[0]], by_loc[SEED[0]], by_loc[READ[0]]
if drawn["number_as_printed"] != read["number_as_printed"]:
    raise SystemExit("REFUSED: %s prints %s but %s prints %s, so they are not the same number and "
                     "withdrawing one as a duplicate would be wrong; values in %s"
                     % (DRAWN[0], drawn["number_as_printed"], READ[0], read["number_as_printed"], WORK))
print("   both rows print %s, so the duplicate claim holds" % drawn["number_as_printed"])
print("   seed prints %s, raw %s" % (seed["number_as_printed"], seed["value_raw"]))

wd_rows = list(csv.DictReader(io.open(WD, encoding="utf-8-sig")))
WDCOLS = list(wd_rows[0].keys()) if wd_rows else REG.COLS + ["withdrawn_because", "superseded_by"]
def withdraw(row, because, pointer):
    r = {c: row.get(c, "") for c in REG.COLS}
    r["withdrawn_because"] = because; r["superseded_by"] = pointer
    return {c: r.get(c, "") for c in WDCOLS}

new_seed_loc = SEED[0].replace(":estimation:bootstrap_seed", ":estimation:bootstrap_seed_ungrouped")
wd_rows.append(withdraw(drawn,
    "A-0205 item 4a: a duplicate of the screening row, the same count under a label that calls "
    "papers read 'drawn'. Not renamed; any printed sentence that cited it now cites the screening row.",
    READ[0]))
wd_rows.append(withdraw(seed,
    "A-0205 item 4b: transform 'integer' grouped the digits, so a seed printed as %s. Re-emitted "
    "ungrouped." % seed["number_as_printed"], new_seed_loc))

keep = [r for r in rows if r["location"] not in (DRAWN[0], SEED[0])]
if len(keep) != len(rows) - 2:
    raise SystemExit("REFUSED: removal took %d rows, expected 2; values in %s" % (len(rows) - len(keep), WORK))

with GUARD.open_for_write(WD, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=WDCOLS); w.writeheader(); w.writerows(wd_rows)
with GUARD.open_for_write(REGP, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=REG.COLS); w.writeheader(); w.writerows(keep)
print("   withdrawn file now %d rows; register now %d" % (len(wd_rows), len(keep)))

REG.set_deliverable(os.path.join(HERE, "results_section_10_estimators_2026-12-14.txt")
                    if False else os.path.join(HERE, "methods_sentence_design_and_validation_2026-12-14.txt"))
REG.emit(float(seed["value_raw"]), "estimation:bootstrap_seed_ungrouped", source_file=META,
         selector="seed; printed ungrouped because a seed is an identifier, not a quantity",
         transform="round 0",
         source_recipe="_bootstrap_meta.json records the seed the stratified cluster bootstrap ran "
                       "under. A-0205 item 4b: the earlier row used transform 'integer', which groups "
                       "digits and printed it as a quantity.")
after = REG.rows(REGP)
got = [r for r in after if r["location"].endswith(":estimation:bootstrap_seed_ungrouped")]
raw = io.open(REGP, "rb").read()
print("   re-emitted as %s" % (got[0]["number_as_printed"] if got else "NOT FOUND"))
print("   register %d rows, %d distinct locations, bom %s"
      % (len(after), len(set(r['location'] for r in after)), raw[:3] == b"\xef\xbb\xbf"))
if not got or "," in got[0]["number_as_printed"]:
    raise SystemExit("REFUSED: the re-emitted seed still groups digits or is missing")
