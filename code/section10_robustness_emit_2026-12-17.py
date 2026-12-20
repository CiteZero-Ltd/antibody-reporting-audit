# -*- coding: utf-8 -*-
"""A-0205 item 2: emit the robustness figure's steps-specified grid, then Section 10 can be drafted.

The register already holds the per-protocol-mean / inherited combination as the results2 rows, so
those four are NOT re-emitted under a second label: that is the fault that got design:papers_drawn
withdrawn. The other five combinations are emitted here, with the four per-field ranges as derived
rows. Values reach disk before any exit.
"""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SRC = os.path.join(ROOT, "11_manual_check", "validation", "scoring",
                   "paper_weighted_measures_ci_2026-12-04.csv")
OUT = os.path.join(HERE, "results_section_10_robustness_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/section10_robustness_values_2026-12-17.txt")
FIELDS = ("cancer", "immunology", "neuroscience", "balanced")
ARMS = ("cancer", "immunology", "neuroscience")
SLUG = {"per-paper mean": "per_paper_mean", "per-protocol mean": "per_protocol_mean",
        "pooled slots": "pooled_slots"}
ALREADY = ("per-protocol mean", "inherited")

rows = [r for r in csv.DictReader(io.open(SRC, encoding="utf-8", errors="replace"))
        if r["quantity"] == "steps_specified"]
print("A-0156 item 6: the columns used, with their values")
print("   steps_specified rows %d" % len(rows))
for c in ("estimator", "definition", "field", "weighted"):
    print("   %-11s %s" % (c, dict(collections.Counter(r[c] for r in rows))))
V = {(r["estimator"], r["definition"], r["field"]):
     (float(r["value"]), float(r["ci_low"]), float(r["ci_high"])) for r in rows}
combos = sorted({(r["estimator"], r["definition"]) for r in rows})
rng = {f: (min(V[(e, d, f)][0] for e, d in combos), max(V[(e, d, f)][0] for e, d in combos))
       for f in FIELDS}
orders = {tuple(sorted(ARMS, key=lambda f: -V[(e, d, f)][0])) for e, d in combos}
io.open(WORK, "w", encoding="utf-8").write(
    "combos %s\nranges %s\norders %s\n" % (combos, rng, orders))
print("working values: %s" % WORK)
if len(combos) != 6 or len(rows) != 24:
    raise SystemExit("REFUSED: %d combinations and %d rows, expected 6 and 24; values in %s"
                     % (len(combos), len(rows), WORK))
if len(orders) != 1:
    print("   NOTE: the field order is NOT constant; it takes %d forms" % len(orders))

REG.set_deliverable(OUT)
recipe = ("paper_weighted_measures_ci_2026-12-04.csv, the robustness grid: steps_specified under "
          "three estimators, the per-paper mean, the per-protocol mean and pooled slots, each under "
          "both evidence definitions, inherited and own-evidence, weighted, with the same bootstrap "
          "as Table 3. The per-protocol-mean inherited cells are already in the register as the "
          "results2 rows and are deliberately not re-emitted here under a second label.")
n = 0
for e, d in combos:
    if (e, d) == ALREADY:
        continue
    for f in FIELDS:
        v, lo, hi = V[(e, d, f)]
        base = "section10:steps_specified_%s_%s_%s" % (SLUG[e], d, f)
        REG.emit(v, base, source_file=SRC,
                 selector="quantity == steps_specified, estimator == %s, definition == %s, field == %s, weighted"
                          % (e, d, f), transform="round 1", source_recipe=recipe); n += 1
for f in FIELDS:
    lo, hi = rng[f]
    for end, val in (("low", lo), ("high", hi)):
        REG.emit(val, "section10:steps_specified_range_%s_%s" % (f, end), source_file=SRC,
                 selector="the %s of the six estimator-by-definition values for field == %s"
                          % ("lowest" if end == "low" else "highest", f),
                 transform="round 1", source_recipe=recipe); n += 1

doc = ["Section 10's robustness grid: steps specified across estimators and evidence definitions", "",
       "A-0205 item 2. Source: %s" % os.path.relpath(SRC, SHARE), "",
       "%-22s %-13s %8s %11s %13s %9s" % ("estimator", "definition", "cancer", "immunology",
                                          "neuroscience", "balanced")]
for e, d in combos:
    doc.append("%-22s %-13s %8s %11s %13s %9s"
               % (e, d, *[REG.fmt(V[(e, d, f)][0], "round 1") for f in FIELDS]))
doc += [""] + ["%-13s range %s to %s" % (f, REG.fmt(rng[f][0], "round 1"), REG.fmt(rng[f][1], "round 1"))
               for f in FIELDS]
doc += ["", "field order, in each of the six combinations: %s"
        % " ; ".join(" > ".join(o) for o in orders), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows (the four per-protocol inherited cells were left to their results2 rows)" % n)
print("field order forms: %s" % " ; ".join(" > ".join(o) for o in orders))
