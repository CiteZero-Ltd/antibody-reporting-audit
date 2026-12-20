# -*- coding: utf-8 -*-
"""A-0196 item 1: emit immunology's share of the summed design weight over all 1,200 papers."""
import csv, collections, datetime, hashlib, importlib.util, io, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
ROOT = os.path.dirname(HERE)
P = os.path.join(ROOT, "11_manual_check", "validation", "stats_pack_2026-12-07b", "papers.csv")
rows = list(csv.DictReader(io.open(P, encoding="utf-8")))
if len(rows) != 1200:
    sys.exit("REFUSED: papers.csv holds %d rows, expected the 1,200 design population" % len(rows))
w = collections.defaultdict(float)
for r in rows:
    w[r["field"]] += float(r["weight"] or 0)
tot = sum(w.values())
if tot <= 0: sys.exit("REFUSED: the weights sum to %r" % tot)
share = {k: 100.0 * v / tot for k, v in w.items()}
for k in sorted(share): print("  %-14s weight %12.2f   share %6.2f%%" % (k, w[k], share[k]))
print("  %-14s weight %12.2f   share %6.2f%%" % ("total", tot, sum(share.values())))
imm = share.get("immunology")
if imm is None: sys.exit("REFUSED: no immunology rows")
OUT = os.path.join(HERE, "results_design_weight_shares_2026-12-15.txt")
if os.path.exists(OUT): sys.exit("REFUSED: the deliverable exists")
n = 0
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    REG.set_deliverable(OUT)
    f.write("Share of the summed design weight by field, all 1,200 papers (A-0196 item 1)\n\n")
    for k in sorted(share):
        REG.emit(share[k], "design:weight_share_%s" % k, source_file=P,
                 selector="sum of weight over rows with field == %s, divided by the sum over all "
                          "1,200 rows" % k,
                 transform="round 1",
                 source_recipe="computed in this run over the whole design population, not an "
                               "estimation set")
        n += 1
        f.write("%-14s %6.2f%%\n" % (k, share[k]))
print("\ndeliverable %s, rows emitted %d" % (os.path.basename(OUT), n))
print("immunology prints as %.1f%%" % imm)
