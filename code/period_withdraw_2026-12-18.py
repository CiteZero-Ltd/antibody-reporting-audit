# -*- coding: utf-8 -*-
"""Withdraw every period: row. Two of the four estimators did not reproduce their printed figure."""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WDR = os.path.join(ROOT, "12_manuscript", "register_withdrawn_2026-12-16.csv")
rows = list(csv.DictReader(io.open(REGCSV, encoding="utf-8")))
keep = [r for r in rows if not r["location"].split(":", 1)[-1].startswith("period:")]
gone = [r for r in rows if r["location"].split(":", 1)[-1].startswith("period:")]
print("period rows to withdraw: %d; register will hold %d" % (len(gone), len(keep)))
if not gone:
    raise SystemExit("REFUSED: nothing to withdraw")
if len(keep) + len(gone) != len(rows):
    raise SystemExit("REFUSED: the split does not close")
wd = list(csv.DictReader(io.open(WDR, encoding="utf-8-sig")))
wcols = list(wd[0])
for r in gone:
    d = dict(r)
    d["withdrawn_because"] = ("two of the four estimators did not reproduce their printed figure: "
                              "steps specified was taken from protocols.csv specified_frac rather "
                              "than the per-protocol mean over steps.csv grouped on protocol_key, "
                              "and the machine-resolvable denominator included the 179 in-house "
                              "primaries, which cannot carry an RRID. Re-emitted on the printed "
                              "estimators.")
    d["superseded_by"] = "supplement_v1_2026-12-17.md:period:*"
    wd.append(d)
for path, data, cols, enc in ((WDR, wd, wcols, "utf-8-sig"),
                              (REGCSV, keep, list(rows[0]), "utf-8")):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for d in data: w.writerow({k: d.get(k, "") for k in cols})
    with GUARD.open_for_write(path, "w", encoding=enc) as f:
        f.write(buf.getvalue())
print("withdrawn file now %d rows; register %d rows" % (len(wd), len(keep)))
