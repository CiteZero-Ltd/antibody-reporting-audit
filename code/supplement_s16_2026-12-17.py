# -*- coding: utf-8 -*-
"""A-0212 item 2: Table S16, dilution stated without an amount."""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
AB = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29/antibodies.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s16_values_2026-12-17.txt")
ab = list(csv.DictReader(io.open(AB, encoding="utf-8", errors="replace")))
T = lambda v: str(v).strip() in ("1", "1.0", "True", "true")
stated = [r for r in ab if T(r["dilution_stated"])]
no_amount = [r for r in stated if not (r["dilution_ratio"] or "").strip()]
with_amount = [r for r in stated if (r["dilution_ratio"] or "").strip()]
byfield = collections.Counter(r["field"] for r in no_amount)
bytech = collections.Counter(r["technique"] for r in no_amount)
field_stated = collections.Counter(r["field"] for r in stated)
io.open(WORK, "w", encoding="utf-8").write(
    "ab %d stated %d no_amount %d with_amount %d\nbyfield %s\nbytech %s\n"
    % (len(ab), len(stated), len(no_amount), len(with_amount), dict(byfield), dict(bytech)))
print("working values: %s" % WORK)
if len(no_amount) + len(with_amount) != len(stated):
    raise SystemExit("REFUSED: the split does not sum to the stated rows; values in %s" % WORK)
print("   reagent rows %d | dilution stated %d | of those without an amount %d"
      % (len(ab), len(stated), len(no_amount)))
REG.set_deliverable(SUP)
recipe = ("antibodies.csv: a reagent row has dilution_stated = 1 when the paper reports a dilution, "
          "and dilution_ratio carries the amount when it is expressible as a ratio. A row with "
          "dilution_stated = 1 and no dilution_ratio is a dilution the paper states without an amount "
          "a reader could use, for example a native unit such as microlitres per test.")
R0 = {r["location"].split(":", 1)[1] for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript",
     "numbers_register_2026-12-12.csv"), encoding="utf-8")) if ":" in r["location"]}
n = 0
em = [("rows_total", len(ab), "reagent rows in the corpus"),
      ("dilution_stated", len(stated), "reagent rows whose paper states a dilution"),
      ("stated_without_amount", len(no_amount),
       "of those, rows with no dilution_ratio: a dilution stated without a usable amount"),
      ("stated_with_amount", len(with_amount), "of those, rows carrying a ratio")]
for f in ("cancer", "immunology", "neuroscience"):
    em.append(("without_amount_%s" % f, byfield.get(f, 0),
               "rows stating a dilution without an amount, field == %s" % f))
    em.append(("stated_%s" % f, field_stated.get(f, 0), "rows stating a dilution, field == %s" % f))
for slug, val, sel in em:
    if "s16:%s" % slug not in R0:
        REG.emit(val, "s16:%s" % slug, source_file=AB, selector=sel, transform="integer",
                 source_recipe=recipe); n += 1
print("emitted %d rows" % n)
R = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
     io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"), encoding="utf-8"))
     if ":" in r["location"]}
g = lambda k: R.get("s16:" + k, "-")
lines = ["", "### Table S16. Dilution stated without an amount", "",
         "Of the %s reagent rows in the corpus, %s state a dilution. In %s of those the record carries "
         "no ratio: the paper says a dilution was used, or gives it in a native unit such as "
         "microlitres per test or micrograms per millilitre, without an amount a reader could apply. "
         "The remaining %s carry a ratio."
         % (g("rows_total"), g("dilution_stated"), g("stated_without_amount"), g("stated_with_amount")), "",
         "| Field | Dilution stated | Of those, without an amount |", "|---|---|---|"]
for f in ("cancer", "immunology", "neuroscience"):
    lines.append("| %s | %s | %s |" % (f, g("stated_%s" % f), g("without_amount_%s" % f)))
lines += ["", "By technique, rows stating a dilution without an amount: %s."
          % ", ".join("%s %d" % (k, v) for k, v in sorted(bytech.items(), key=lambda x: -x[1])), "",
          "Rows: `s16:rows_total`, `s16:dilution_stated`, `s16:stated_without_amount`, "
          "`s16:stated_with_amount`, and `s16:stated_<field>` and `s16:without_amount_<field>` for "
          "each field.", "",
          "Sources: `analysis-files-2026-09-29/antibodies.csv`.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S16 appended; supplement now %d bytes" % os.path.getsize(SUP))
