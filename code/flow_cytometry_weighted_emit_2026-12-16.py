# -*- coding: utf-8 -*-
"""A-0202 item 2: flow cytometry's share of protocols, weighted, from the current pack.

What this replaces. An earlier note of mine said v0.4's 29.0 / 54.9 / 9.0 came from "the September
files" and that the pack was "a different protocol set". That explanation was wrong and is withdrawn
here. September's analysis-files protocols.csv and the pack's protocols.csv agree on every count that
bears on this figure, and both give 60.4% for immunology unweighted and 54.94% weighted. The
difference between the two numbers is the estimator, not the data.

What is emitted. The weighted share per field and the field-balanced mean, which is what Table 2
prints; and the unweighted share beside each, labelled and not printed. v0.4's own printed figures
are parsed from the export, not typed, and reported against the weighted ones.

No assertion here checks agreement with a previous result (A-0198 item 2). The comparison with v0.4
is computed, printed and emitted whatever it shows; only internal consistency can stop the run, and
if it does, the computed values are on disk first (A-0200 item 2).
"""
import collections, csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

PACK = os.path.join(ROOT, "11_manual_check", "validation", "stats_pack_2026-12-06")
PROTOS = os.path.join(PACK, "protocols.csv")
PAPERS = os.path.join(PACK, "papers.csv")
SEPT = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                          "analysis-files-2026-09-26/protocols.csv")
V04 = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
OUT = os.path.join(HERE, "results_flow_cytometry_weighted_2026-12-16.txt")
WORK = os.path.expanduser("~/b15/flow_cytometry_values_2026-12-16.txt")
FIELDS = ("cancer", "immunology", "neuroscience")

pr = list(csv.DictReader(io.open(PROTOS, encoding="utf-8", errors="replace")))
pa = list(csv.DictReader(io.open(PAPERS, encoding="utf-8", errors="replace")))
print("A-0156 item 6: every column used as a factor or key, with its values")
print("   protocols.csv rows   %d" % len(pr))
print("   technique            %s" % dict(collections.Counter(r["technique"] for r in pr)))
print("   field                %s" % dict(collections.Counter(r["field"] for r in pr)))
print("   rows carrying weight %d" % len([r for r in pr if r.get("weight")]))

pw = {r["paper_id"]: float(r["weight"]) for r in pa if r.get("weight")}
mismatch = [r["protocol_id"] for r in pr
            if r.get("weight") and r["paper_id"] in pw
            and abs(float(r["weight"]) - pw[r["paper_id"]]) > 1e-9]

vals, rows = {}, {}
for f in FIELDS:
    sub = [r for r in pr if r["field"] == f]
    facs = [r for r in sub if r["technique"] == "FACS"]
    wn = sum(float(r["weight"]) for r in facs); wd = sum(float(r["weight"]) for r in sub)
    vals["weighted_" + f] = 100.0 * wn / wd
    vals["unweighted_" + f] = 100.0 * len(facs) / len(sub)
    rows[f] = (len(facs), len(sub))
vals["weighted_all"] = sum(vals["weighted_" + f] for f in FIELDS) / 3.0
vals["unweighted_all"] = sum(vals["unweighted_" + f] for f in FIELDS) / 3.0

# September's file, for the record: the same figure, which is why the old explanation is withdrawn
sp = list(csv.DictReader(io.open(SEPT, encoding="utf-8", errors="replace")))
sept = {}
for f in FIELDS:
    sub = [r for r in sp if r["field"] == f]
    sept[f] = 100.0 * len([r for r in sub if r["technique"] == "FACS"]) / len(sub)

# v0.4's printed figures, parsed from the export rather than typed
line = [l for l in io.open(V04, encoding="utf-8") if "Flow cytometry, share of protocols" in l]
printed = re.findall(r"(\d+\.\d)%", line[0]) if line else []

with io.open(WORK, "w", encoding="utf-8") as f:
    for k in sorted(vals): f.write("%s %.4f\n" % (k, vals[k]))
    f.write("september %s\n" % {k: round(v, 4) for k, v in sept.items()})
    f.write("v0.4 printed %s\nweight mismatches %d\n" % (printed, len(mismatch)))
print("   working values       %s" % WORK)

if mismatch:
    raise SystemExit("REFUSED: %d protocol rows carry a weight differing from their paper's; "
                     "values are in %s" % (len(mismatch), WORK))
if len(printed) != 3:
    raise SystemExit("REFUSED: parsed %d printed figures from v0.4, expected 3; values in %s"
                     % (len(printed), WORK))

print("\nthe two estimators on the same rows")
for f in FIELDS:
    n, d = rows[f]
    print("   %-13s FACS %4d of %4d   weighted %s   unweighted %s   September unweighted %s"
          % (f, n, d, REG.fmt(vals["weighted_" + f], "round 1 percent"),
             REG.fmt(vals["unweighted_" + f], "round 1 percent"),
             REG.fmt(sept[f], "round 1 percent")))
print("   %-13s %14s weighted %s   unweighted %s"
      % ("All (balanced)", "", REG.fmt(vals["weighted_all"], "round 1 percent"),
         REG.fmt(vals["unweighted_all"], "round 1 percent")))

print("\nagainst what v0.4 prints, parsed from the export")
agree = []
for f, p in zip(FIELDS, printed):
    got = REG.fmt(vals["weighted_" + f], "round 1 percent")
    agree.append(got == p + "%")
    print("   %-13s computed weighted %-7s v0.4 prints %-7s %s"
          % (f, got, p + "%", "same" if got == p + "%" else "DIFFERS"))
verdict = ("v0.4's printed figures are the WEIGHTED share" if all(agree)
           else "v0.4's printed figures match neither estimator exactly")
print("   %s" % verdict)

REG.set_deliverable(OUT)
recipe = ("protocols.csv, one row per protocol; flow cytometry is technique == FACS. The weighted "
          "share divides the summed sampling weight of a field's FACS rows by the summed weight of "
          "all its protocol rows, the weighting the Methods state for every estimate; the unweighted "
          "share divides the row counts. The protocol row's own weight equals its paper's weight in "
          "every row, checked here, so the two weighting routes give one answer. All is the "
          "field-balanced mean of the three field figures, each field counted once. September's "
          "analysis-files protocols.csv gives the same shares, so the earlier explanation that the "
          "pack was a different protocol set is withdrawn: the two numbers differ by estimator only.")
n = 0
for f in FIELDS:
    cnt, den = rows[f]
    REG.emit(vals["weighted_" + f], "flow_cytometry:weighted_%s" % f, source_file=PROTOS,
             selector="field == %s, technique == FACS, %d of %d protocol rows, weighted by the "
                      "sampling weight" % (f, cnt, den),
             transform="round 1 percent", source_recipe=recipe); n += 1
    REG.emit(vals["unweighted_" + f], "flow_cytometry:unweighted_%s_not_printed" % f,
             source_file=PROTOS,
             selector="field == %s, technique == FACS, %d of %d protocol rows, unweighted row "
                      "counts; NOT PRINTED, recorded beside the weighted figure" % (f, cnt, den),
             transform="round 1 percent", source_recipe=recipe); n += 1
REG.emit(vals["weighted_all"], "flow_cytometry:weighted_all_balanced", source_file=PROTOS,
         selector="field-balanced mean of the three fields' weighted shares, each field counted once",
         transform="round 1 percent", source_recipe=recipe); n += 1
REG.emit(vals["unweighted_all"], "flow_cytometry:unweighted_all_balanced_not_printed",
         source_file=PROTOS,
         selector="field-balanced mean of the three fields' unweighted shares; NOT PRINTED",
         transform="round 1 percent", source_recipe=recipe); n += 1

doc = ["Flow cytometry's share of protocols: the weighted figure, and the unweighted one beside it",
       "",
       "A-0202 item 2. Source: %s" % os.path.relpath(PROTOS, SHARE), "",
       "field          FACS rows   of all   weighted   unweighted"]
for f in FIELDS:
    cnt, den = rows[f]
    doc.append("%-13s %9d %8d   %8s   %10s"
               % (f, cnt, den, REG.fmt(vals["weighted_" + f], "round 1 percent"),
                  REG.fmt(vals["unweighted_" + f], "round 1 percent")))
doc += ["%-13s %9s %8s   %8s   %10s"
        % ("All (balanced)", "", "", REG.fmt(vals["weighted_all"], "round 1 percent"),
           REG.fmt(vals["unweighted_all"], "round 1 percent")),
        "",
        "Which of the two v0.4's figures were: %s." % verdict,
        "v0.4 prints %s for the three fields and leaves the All cell empty."
        % ", ".join(p + "%" for p in printed),
        "",
        "The weighted share is the one Table 2 prints. The unweighted share is recorded because it",
        "is the figure the pack reports and the one an earlier note of mine wrongly attributed to a",
        "different protocol set; September's own protocols.csv gives %s for immunology unweighted,"
        % REG.fmt(sept["immunology"], "round 1 percent"),
        "the same as the pack, so the data are not in question and only the estimator differs.", ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows" % n)
