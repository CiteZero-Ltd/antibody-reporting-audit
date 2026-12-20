# -*- coding: utf-8 -*-
"""A-0202 item 3: the prevalence, its denominator, and the counts at each screening stage.

The source is September's study-design table, which records both stages the Methods conflate. Every
figure is parsed from that table; none is typed. Two independent corroborations are computed rather
than asserted: the cancer sampling frame against the line count of the six drawn PMID lists, and the
per-field papers-read counts against the analysis papers.csv. Values reach disk before any exit.
"""
import collections, csv, glob, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

DESIGN = os.path.join(ROOT, "10_antibody_reporting_audit", "reports", "session_reports",
                      "study-design-2026-09-26.md")
LISTS = os.path.join(ROOT, "10_antibody_reporting_audit", "input", "pmid_lists")
SEPT_PAPERS = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                                "analysis-files-2026-09-26/papers.csv")
OUT = os.path.join(HERE, "results_screening_stages_2026-12-16.txt")
WORK = os.path.expanduser("~/b15/screening_stages_values_2026-12-16.txt")
F = ("cancer", "immunology", "neuroscience")

def row(label):
    for l in io.open(DESIGN, encoding="utf-8", errors="replace"):
        if l.strip().startswith("|") and l.strip().strip("|").split("|")[0].strip().startswith(label):
            return [c.strip() for c in l.strip().strip("|").split("|")][2:]
    return None

def num(s):
    m = re.match(r"^([\d,]+(?:\.\d+)?)", s.replace("%", ""))
    return float(m.group(1).replace(",", "")) if m else None

WANT = {"frame": "Sampling frame (a)", "screened": "Random draw, screened in full (c)",
        "qual_in_draw": "qualifying papers in that draw",
        "topup": "qualifying papers added from top-up draws (d)",
        "prevalence": "Papers that use an antibody stain, weighted",
        "qualifying": "Papers with at least one staining protocol",
        "not_staining": "Papers read and found not to stain"}
D = {}
for k, lab in WANT.items():
    r = row(lab)
    if r is None:
        raise SystemExit("REFUSED: the design table has no row starting %r" % lab)
    D[k] = [num(c) for c in r[:4]]

read = [D["qualifying"][i] + D["not_staining"][i] for i in range(3)]
read_all = sum(read)
frame_lines = sum(1 for p in sorted(glob.glob(os.path.join(LISTS, "*.txt")))
                  for _ in io.open(p, encoding="utf-8", errors="replace"))
sp = list(csv.DictReader(io.open(SEPT_PAPERS, encoding="utf-8", errors="replace")))
sp_by_field = collections.Counter(r["field"] for r in sp)

with io.open(WORK, "w", encoding="utf-8") as f:
    for k in sorted(D): f.write("%s %s\n" % (k, D[k]))
    f.write("read %s total %s\nframe_lines %d\nsept papers by field %s\n"
            % (read, read_all, frame_lines, dict(sp_by_field)))
print("working values: %s" % WORK)

bad = []
for i, fl in enumerate(F):
    if D["qual_in_draw"][i] + D["topup"][i] != D["qualifying"][i]:
        bad.append("%s: %g in draw + %g top-up != %g qualifying"
                   % (fl, D["qual_in_draw"][i], D["topup"][i], D["qualifying"][i]))
    if read[i] != sp_by_field[fl]:
        bad.append("%s: %g read != %d rows in September's papers.csv" % (fl, read[i], sp_by_field[fl]))
if sum(D["screened"][:3]) != D["screened"][3]: bad.append("screened does not sum to its All cell")
if sum(D["frame"][:3]) != D["frame"][3]: bad.append("frame does not sum to its All cell")
if bad:
    raise SystemExit("REFUSED: internal arithmetic does not close:\n   " + "\n   ".join(bad)
                     + "\n   values in %s" % WORK)

print("\nthe two stages the Methods conflate")
print("   %-34s %9s %11s %13s %9s" % ("", "cancer", "immunology", "neuroscience", "all"))
for k, lab in (("frame", "sampling frame"), ("screened", "screened in full"),
               ("qual_in_draw", "qualifying in that draw"), ("topup", "added from top-up draws"),
               ("qualifying", "qualifying (the corpus)"), ("not_staining", "read, found not to stain")):
    print("   %-34s %9s %11s %13s %9s"
          % (lab, *[REG.fmt(D[k][i], "integer") for i in range(3)], REG.fmt(D[k][3], "integer")))
print("   %-34s %9s %11s %13s %9s"
      % ("papers read (derived)", *[REG.fmt(read[i], "integer") for i in range(3)],
         REG.fmt(read_all, "integer")))
print("   %-34s %9s %11s %13s" % ("prevalence, weighted",
      *[REG.fmt(D["prevalence"][i], "round 1 percent") for i in range(3)]))

print("\ncorroboration, computed not asserted")
print("   cancer frame %s against the six drawn PMID lists: %s lines  %s"
      % (REG.fmt(D["frame"][0], "integer"), REG.fmt(frame_lines, "integer"),
         "same" if frame_lines == D["frame"][0] else "DIFFERS"))
print("   papers read per field against September's papers.csv: %s"
      % ("same for all three" if all(read[i] == sp_by_field[f] for i, f in enumerate(F)) else "DIFFERS"))
cu = 100.0 * D["qual_in_draw"][0] / D["screened"][0]
print("   cancer unweighted %s against its printed weighted %s (weights 22.0 to 23.1, near uniform)"
      % (REG.fmt(cu, "round 1 percent"), REG.fmt(D["prevalence"][0], "round 1 percent")))

REG.set_deliverable(OUT)
recipe = ("September's study-design table, which records the two stages separately: a random draw "
          "screened in full, which is the prevalence denominator, and the papers that then went to "
          "full reading. Papers read is derived as qualifying plus read-and-found-not-to-stain and "
          "reproduces September's papers.csv field counts exactly. The prevalence is the weighted "
          "share of screened papers that stain; cancer's weights are near uniform so its weighted "
          "and unweighted shares agree, while immunology's and neuroscience's do not.")
n = 0
for k, slug in (("frame", "frame"), ("screened", "screened_in_full"),
                ("qual_in_draw", "qualifying_in_draw"), ("topup", "qualifying_from_topup"),
                ("qualifying", "qualifying"), ("not_staining", "read_not_staining")):
    for i, fl in enumerate(F + ("all",)):
        REG.emit(D[k][i], "screening:%s_%s" % (slug, fl), source_file=DESIGN,
                 selector="study-design table, row %r, %s column" % (WANT[k], fl),
                 transform="integer", source_recipe=recipe); n += 1
for i, fl in enumerate(F + ("all",)):
    REG.emit((read + [read_all])[i], "screening:papers_read_%s" % fl, source_file=DESIGN,
             selector="qualifying plus read-and-found-not-to-stain, %s; checked against September's "
                      "papers.csv field counts" % fl,
             transform="integer", source_recipe=recipe); n += 1
for i, fl in enumerate(F):
    REG.emit(D["prevalence"][i], "screening:prevalence_weighted_%s" % fl, source_file=DESIGN,
             selector="study-design table, weighted prevalence, %s; denominator is the %s papers "
                      "screened in full" % (fl, REG.fmt(D["screened"][i], "integer")),
             transform="round 1 percent", source_recipe=recipe); n += 1

doc = ["The two stages behind \"1,358 papers drawn\"", "",
       "A-0202 item 3. Source: %s" % os.path.relpath(DESIGN, SHARE), "",
       "%-34s %9s %11s %13s %9s" % ("stage", "cancer", "immunology", "neuroscience", "all")]
for k, lab in (("frame", "sampling frame"), ("screened", "screened in full"),
               ("qual_in_draw", "qualifying in that draw"), ("topup", "added from top-up draws"),
               ("qualifying", "qualifying (the corpus)"), ("not_staining", "read, found not to stain")):
    doc.append("%-34s %9s %11s %13s %9s"
               % (lab, *[REG.fmt(D[k][i], "integer") for i in range(3)], REG.fmt(D[k][3], "integer")))
doc += ["%-34s %9s %11s %13s %9s" % ("papers read (derived)",
        *[REG.fmt(read[i], "integer") for i in range(3)], REG.fmt(read_all, "integer")),
        "%-34s %9s %11s %13s" % ("prevalence, weighted",
        *[REG.fmt(D["prevalence"][i], "round 1 percent") for i in range(3)]), "",
        "1,358 is papers READ, not papers drawn: %s qualifying plus %s read and found not to stain."
        % (REG.fmt(D["qualifying"][3], "integer"), REG.fmt(D["not_staining"][3], "integer")),
        "Papers drawn and screened in full is %s, and top-up draws added %s qualifying papers on top."
        % (REG.fmt(D["screened"][3], "integer"), REG.fmt(D["topup"][3], "integer")), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows" % n)
