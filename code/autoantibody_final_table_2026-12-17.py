# -*- coding: utf-8 -*-
"""A-0211 item 1: the final table and the four counts. Nothing is recomputed; build_pack.py untouched.

The nine papers are those where a patient's or an animal's serum, plasma or CSF is applied as the
staining reagent, each ruled from the sentence quoted in the note. Their current flags come from the
kit's own per-paper computation, so they are the values Table 3 and Results 4 actually use.
"""
import collections, importlib.util, io, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SNAP = os.path.expanduser("~/mnt/startup/manuscript-corpus/snapshots/2026-09-26-final")
OUT = os.path.join(HERE, "results_autoantibody_disclosure_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/autoantibody_final_values_2026-12-17.txt")
APPLIED = ["PMC10471972", "PMC10561387", "PMC10587499", "PMC11141242", "PMC11484855",
           "PMC12176902", "PMC8041046", "PMC8986157", "PMC9799719"]
ANALYTE = ["PMC10291268", "PMC8928368"]
ALREADY_COUNTED = {"PMC9799719"}

KITPY = os.path.join(HERE, "build_paper_level_kit.py")
src = io.open(KITPY, encoding="utf-8").read().split("\n")
cut = [i for i, l in enumerate(src) if l.strip().startswith("draws = [[")][0]
NS = {"__name__": "kp", "__file__": KITPY}
exec(compile("\n".join(src[:cut + 1]), KITPY, "exec"), NS)
ident = NS["stat"][("identifies_every_primary", "per-paper")]
frep = NS["stat"][("fully_reproducible", "per-paper")]
field_of = NS["field_of"]

rows = []
for pid in APPLIED:
    inpop = pid in ident
    rows.append({"pid": pid, "counted": pid in ALREADY_COUNTED, "in_1190": inpop,
                 "ident": (int(ident[pid][0]) if inpop else None),
                 "frep": (int(frep[pid][0]) if pid in frep else None),
                 "field": field_of.get(pid, "?")})
not_counted = [r for r in rows if not r["counted"]]
pass_ident = [r for r in not_counted if r["ident"] == 1]
pass_frep = [r for r in pass_ident if r["frep"] == 1]
io.open(WORK, "w", encoding="utf-8").write(
    "applied %d not_counted %d pass_ident %s pass_frep %s\n"
    % (len(rows), len(not_counted), [r["pid"] for r in pass_ident], [r["pid"] for r in pass_frep]))
print("working values: %s" % WORK)
if len(rows) != 9 or len(not_counted) != 8:
    raise SystemExit("REFUSED: %d applied and %d not counted, expected 9 and 8; values in %s"
                     % (len(rows), len(not_counted), WORK))
print("\n%-13s %-13s %-9s %-9s %-11s %s" % ("paper", "field", "counted", "in 1,190",
                                            "identifies", "fully reproducible"))
for r in sorted(rows, key=lambda x: x["pid"]):
    print("%-13s %-13s %-9s %-9s %-11s %s"
          % (r["pid"], r["field"], "yes" if r["counted"] else "no", "yes" if r["in_1190"] else "no",
             "-" if r["ident"] is None else ("yes" if r["ident"] else "no"),
             "-" if r["frep"] is None else ("yes" if r["frep"] else "no")))
print("\ncounts")
print("   papers where the rule applies                         %d" % len(rows))
print("   of those, whose serum is not counted                  %d" % len(not_counted))
print("   of those, currently passing identifies_every_primary  %d  %s"
      % (len(pass_ident), [r["pid"] for r in pass_ident]))
print("   of those, currently passing fully_reproducible        %d  %s"
      % (len(pass_frep), [r["pid"] for r in pass_frep]))

REG.set_deliverable(OUT)
recipe = ("the nine papers where a patient's or an animal's serum, plasma or CSF is applied as the "
          "staining reagent, each ruled from the paper's own Methods sentence. Current flags are the "
          "kit's per-paper values, the ones Table 3 and Results 4 use. The rule is disclosed and not "
          "applied, so no figure is recomputed.")
n = 0
for slug, val, sel in (
        ("rule_applies", len(rows), "papers where patient or animal serum, plasma or CSF is applied as the staining reagent"),
        ("serum_not_counted", len(not_counted), "of those, papers whose specimen is not counted as a primary antibody"),
        ("not_counted_passing_identification", len(pass_ident),
         "of those, papers that currently pass identifies_every_primary; the largest possible effect on that figure"),
        ("not_counted_passing_full_reproducibility", len(pass_frep),
         "of those, papers that currently pass fully_reproducible under the September rule; the largest possible effect on that figure")):
    REG.emit(val, "autoab:%s" % slug, source_file=os.path.join(SNAP, "immunology", "papers.jsonl"),
             selector=sel, transform="integer", source_recipe=recipe); n += 1
print("\nemitted %d rows" % n)
doc = ["Serum applied as a staining reagent: the disclosure table", "",
       "A-0211 item 1. The rule is stated, not applied; no figure is recomputed.", "",
       "%-13s %-13s %-9s %-9s %-11s %s" % ("paper", "field", "counted", "in 1,190", "identifies",
                                           "fully repro")]
for r in sorted(rows, key=lambda x: x["pid"]):
    doc.append("%-13s %-13s %-9s %-9s %-11s %s"
               % (r["pid"], r["field"], "yes" if r["counted"] else "no",
                  "yes" if r["in_1190"] else "no",
                  "-" if r["ident"] is None else ("yes" if r["ident"] else "no"),
                  "-" if r["frep"] is None else ("yes" if r["frep"] else "no")))
doc += ["", "analyte, so the rule does not reach them: %s" % ", ".join(ANALYTE), "",
        "counts",
        "   rule applies                                        %d" % len(rows),
        "   of those, specimen not counted                      %d" % len(not_counted),
        "   of those, currently passing identification          %d" % len(pass_ident),
        "   of those, currently passing full reproducibility    %d" % len(pass_frep), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("written: %s" % os.path.relpath(OUT, SHARE))
