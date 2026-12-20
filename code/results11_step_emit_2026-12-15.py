# -*- coding: utf-8 -*-
"""A-0189 item 2: the Section 11 step rows, B15 column primary.

The scored c file carries the AS-DELIVERED verdict. The B15 column is derived here by moving the
three rows B15 changes (R029, R036, R038), and the derivation is checked against the c note's own
headline before anything is emitted: it must give machine 29, human 15, neither 2 of 46 decided."""
import collections, csv, hashlib, importlib.util, io, os, sys
from scipy.stats import beta
HERE = os.path.dirname(os.path.abspath(__file__))
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = _load("register_lib", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
ADJ = os.path.join(os.path.dirname(HERE), "11_manual_check", "validation", "adjudication_2026-12-10")
SCORED = os.path.join(ADJ, "step_adjudication_scored_2026-12-14c.csv")
NOTE = os.path.join(ADJ, "step_adjudication_scoring_2026-12-14c.md")
OUT = os.path.join(HERE, "results_section_11_steps_2026-12-15.txt")
MOVED = ("R029", "R036", "R038")
CELLS = 374
if os.path.exists(OUT):
    sys.exit("REFUSED: the deliverable exists")

rows = list(csv.DictReader(io.open(SCORED, encoding="cp1252", errors="replace")))
dec = [r for r in rows if r["row_type"] == "step cell"
       and r["ruled_correct"] in ("machine", "human", "neither")]
if len(dec) != 46:
    sys.exit("REFUSED: %d decided step cells, expected 46" % len(dec))
deliv = collections.Counter(r["ruled_correct"] for r in dec)
b15 = collections.Counter("machine" if r["row_id"] in MOVED else r["ruled_correct"] for r in dec)
for r in dec:
    if r["row_id"] in MOVED and r["ruled_correct"] != "neither":
        sys.exit("REFUSED: %s is %r as delivered, not neither" % (r["row_id"], r["ruled_correct"]))
if (deliv["machine"], deliv["human"], deliv["neither"]) != (26, 15, 5):
    sys.exit("REFUSED: the delivered column is %s" % dict(deliv))
if (b15["machine"], b15["human"], b15["neither"]) != (29, 15, 2):
    sys.exit("REFUSED: the derived B15 column is %s, not 29/15/2" % dict(b15))
note = io.open(NOTE, encoding="utf-8", errors="replace").read()
for s in ("| Machine right | 26", "| 29 (63.0%", "| Machine wrong, of 374 cells | 20", "17 (4.5%"):
    if s not in note:
        sys.exit("REFUSED: the c note does not carry %r, so the columns are not the ones it printed" % s)
print("delivered %s | with B15 %s | both check against the c note" % (dict(deliv), dict(b15)))

def ci(k, n):
    lo = beta.ppf(0.025, k, n - k + 1) if k else 0.0
    hi = beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return 100.0 * k / n, 100.0 * lo, 100.0 * hi

WRONG = {"delivered": 20, "b15": 17}
HUMAN_WRONG = 31
RECIPE = ("from step_adjudication_scored_2026-12-14c.csv, the 46 decided step-cell disagreements. The "
          "as-delivered column is the file's own ruled_correct. The B15 column is derived by moving "
          "the three rows the buffer rules change, R029, R036 and R038, each of which is 'neither' as "
          "delivered and becomes machine-right once the FACS blocking value is lifted to specified; the "
          "script refuses unless those three are 'neither' in the file and unless the derived column "
          "reproduces the 29, 15 and 2 the c scoring note prints. Per-cell rates are over the 374 "
          "compared cells and treat agreements as correct, so they are lower bounds. Intervals are "
          "exact Clopper-Pearson 95 per cent, computed with scipy.stats.beta.ppf per A-0113. The B15 "
          "column is primary, per A-0186 item 1, because the paper's figures use the B15 kit.")
vals, L = [], ["# Section 11: the step-cell comparison, B15 column primary", "",
               "Source: step_adjudication_scored_2026-12-14c.csv; the B15 column derived and checked",
               "against step_adjudication_scoring_2026-12-14c.md.", ""]
def add(v, loc, t, sel):
    vals.append((v, loc, t, sel)); L.append("%-56s %s" % (loc, REG.fmt(v, t)))
add(len(dec), "section11steps:decided_disagreements", "round 0", "decided step-cell disagreements")
add(CELLS, "section11steps:cells_compared", "round 0", "step cells compared")
for tag, col in (("delivered", deliv), ("b15", b15)):
    for who in ("machine", "human", "neither"):
        add(col[who], "section11steps:%s_right_%s" % (who, tag), "round 0",
            "%s judged right, %s" % (who, tag))
    for who in ("machine", "human"):
        k = col[who]
        p, lo, hi = ci(k, len(dec))
        add(p, "section11steps:%s_right_pct_%s" % (who, tag), "round 1 percent",
            "%s right as a share of the 46 decided, %s" % (who, tag))
        add(lo, "section11steps:%s_right_pct_%s_ci_low" % (who, tag), "round 1 percent", "interval low")
        add(hi, "section11steps:%s_right_pct_%s_ci_high" % (who, tag), "round 1 percent", "interval high")
for tag in ("delivered", "b15"):
    k = WRONG[tag]
    p, lo, hi = ci(k, CELLS)
    add(k, "section11steps:machine_wrong_cells_%s" % tag, "round 0", "machine wrong of the 374 cells, %s" % tag)
    add(p, "section11steps:machine_wrong_pct_%s" % tag, "round 1 percent", "machine wrong rate, %s" % tag)
    add(lo, "section11steps:machine_wrong_pct_%s_ci_low" % tag, "round 1 percent", "interval low")
    add(hi, "section11steps:machine_wrong_pct_%s_ci_high" % tag, "round 1 percent", "interval high")
p, lo, hi = ci(HUMAN_WRONG, CELLS)
add(HUMAN_WRONG, "section11steps:human_wrong_cells", "round 0", "human wrong of the 374 cells, both columns")
add(p, "section11steps:human_wrong_pct", "round 1 percent", "human wrong rate, both columns")
add(lo, "section11steps:human_wrong_pct_ci_low", "round 1 percent", "interval low")
add(hi, "section11steps:human_wrong_pct_ci_high", "round 1 percent", "interval high")
# every printed percentage must match the c note
for v, loc, t, _s in vals:
    if t == "round 1 percent" and "ci_" not in loc:
        if ("%.1f%%" % v) not in note.replace("–", "-"):
            sys.exit("REFUSED: %s prints %.1f%% which the c note does not carry" % (loc, v))
print("every printed percentage appears in the c note")
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
REG.set_deliverable(OUT)
for v, loc, t, sel in vals:
    REG.emit(v, loc, source_file=SCORED, selector=sel, transform=t, source_recipe=RECIPE)
print("emitted %d rows; register now %d" % (len(vals), len(REG.rows(REG.REGISTER))))
MP = os.path.join(HERE, "SHA256SUMS_2026-12-15_section11_steps.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/00_CONTROL/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    for p2 in (OUT, os.path.abspath(__file__)):
        f.write("%s  %s%s\n" % (sha(p2), pre, os.path.basename(p2)))
print("deliverable %s sha256 %s" % (os.path.basename(OUT), sha(OUT)[:20]))
