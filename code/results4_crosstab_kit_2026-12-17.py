# -*- coding: utf-8 -*-
"""A-0206 item 1: Results 4, cross-tabulated from build_paper_level_kit.py's own per-paper flags.

How the reuse works. The kit script's per-paper flags are complete by the line that defines ALLP, and
everything after it is aggregation. This script reads the kit script's source, cuts it immediately
after the bootstrap draws are built, and executes that prefix in a private namespace. Nothing is
written by the prefix, so the frozen kit CSV is untouched, and the flags, weights, 28 strata,
estimator, balanced mean and 2,000 draws are the kit's own rather than a parallel reading of them.

Population. stat[("identifies_every_primary","per-paper")] is populated only where the paper has at
least one primary, so its key set IS the 1,190, which is the population A-0206 item 1 names. The
completeness flag is defined on all papers with protocols, so its margin is reported on both bases.

Nothing is typed: Table 3's printed values are read from paper_level_kit_2026-12-07.csv.
"""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
KITPY = os.path.join(HERE, "build_paper_level_kit.py")
KITCSV = os.path.join(ROOT, "11_manual_check", "validation", "scoring", "paper_level_kit_2026-12-07.csv")
OUT = os.path.join(HERE, "results_section_4_crosstab_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/results4_kit_values_2026-12-17.txt")
ARMS = ("cancer", "immunology", "neuroscience")

src = io.open(KITPY, encoding="utf-8").read().split("\n")
cut = [i for i, l in enumerate(src) if l.strip().startswith("draws = [[")]
if len(cut) != 1:
    raise SystemExit("REFUSED: found %d candidate cut lines in the kit script" % len(cut))
prefix = "\n".join(src[:cut[0] + 1])
if "DictWriter" in prefix or "open_for_write" in prefix:
    raise SystemExit("REFUSED: the prefix would write something; cut is wrong")
NS = {"__name__": "kit_prefix", "__file__": KITPY}
exec(compile(prefix, KITPY, "exec"), NS)
stat, est, bal, draws = NS["stat"], NS["est"], NS["bal"], NS["draws"]
papers_of, field_of, ALLP = NS["papers_of"], NS["field_of"], NS["ALLP"]

IDK = ("identifies_every_primary", "per-paper")
CPK = ("all_protocols_complete", "per-paper")
FRK = ("fully_reproducible", "per-paper")
ident, compl = stat[IDK], stat[CPK]
POP = sorted(ident)
print("\nA-0156 item 6: the keys used, with their sizes")
print("   identifies_every_primary per-paper : %d papers" % len(ident))
print("   all_protocols_complete  per-paper : %d papers" % len(compl))
print("   fully_reproducible      per-paper : %d papers" % len(stat[FRK]))
print("   strata                            : %d" % len(papers_of))
print("   bootstrap draws                   : %d" % len(draws))
print("   field split of the population      : %s"
      % dict(collections.Counter(field_of[p] for p in POP)))
io.open(WORK, "w", encoding="utf-8").write(
    "pop %d compl %d strata %d draws %d\n" % (len(POP), len(compl), len(papers_of), len(draws)))
print("working values: %s" % WORK)
if len(POP) != 1190:
    raise SystemExit("REFUSED: the identification key covers %d papers, not 1,190; values in %s"
                     % (len(POP), WORK))
if len(papers_of) != 28:
    raise SystemExit("REFUSED: %d strata, not 28; values in %s" % (len(papers_of), WORK))

# the four joint cells, defined on the 1,190
CELLS = [("identified_complete", 1.0, 1.0), ("identified_incomplete", 1.0, 0.0),
         ("notidentified_complete", 0.0, 1.0), ("notidentified_incomplete", 0.0, 0.0)]
for name, a, b in CELLS:
    d = {}
    for pid in POP:
        if pid in compl:
            d[pid] = (1.0 if (ident[pid][0] == a and compl[pid][0] == b) else 0.0, 1.0)
    stat[(name, "per-paper")] = d
dident = {pid: (1.0 if compl[pid][0] == 0.0 else 0.0, 1.0)
          for pid in POP if pid in compl and ident[pid][0] == 1.0}
stat[("derived_identified_with_an_incomplete", "per-paper")] = dident
# completeness on the 1,190, for the basis comparison
stat[("all_protocols_complete_on_1190", "per-paper")] = {pid: compl[pid] for pid in POP if pid in compl}

def pctl(xs, q):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, max(0, int(q * len(xs))))] if xs else None
def ci(key, pids_filter=None):
    pt = bal((key, "per-paper"), ALLP)
    reps = [bal((key, "per-paper"), d) for d in draws]
    return pt, pctl(reps, 0.025), pctl(reps, 0.975)

print("\nmargins, against Table 3's own file")
t3 = {(r["quantity"], r["field"]): r["value"]
      for r in csv.DictReader(io.open(KITCSV, encoding="utf-8", errors="replace"))}
for q, lab in (("identifies_every_primary", "identifies every primary"),
               ("fully_reproducible", "fully reproducible")):
    pt, lo, hi = ci(q)
    print("   %-26s computed %6s   Table 3 prints %6s   %s"
          % (lab, REG.fmt(pt, "round 1"), REG.fmt(float(t3[(q, "balanced")]), "round 1"),
             "same" if REG.fmt(pt, "round 1") == REG.fmt(float(t3[(q, "balanced")]), "round 1") else "DIFFERS"))
c1200 = bal(CPK, ALLP); c1190 = bal(("all_protocols_complete_on_1190", "per-paper"), ALLP)
print("   %-26s on 1,200 %6s   on 1,190 %6s   Table 3 prints %s (1,200 basis)"
      % ("every protocol complete", REG.fmt(c1200, "round 1"), REG.fmt(c1190, "round 1"),
         REG.fmt(float(t3[("all_protocols_complete", "balanced")]), "round 1")))

print("\nthe cross-tabulation, on the %d papers with a primary" % len(POP))
res = {}
for name, a, b in CELLS + [("derived_identified_with_an_incomplete", None, None)]:
    pt, lo, hi = ci(name)
    den = len(dident) if a is None else len([p for p in POP if p in compl])
    cnt = sum(1 for p in (dident if a is None else POP)
              if (compl.get(p, (None,))[0] == 0.0) if a is None) if a is None else \
          sum(1 for p in POP if p in compl and ident[p][0] == a and compl[p][0] == b)
    res[name] = (pt, lo, hi, cnt, den)
    print("   %-40s %6s [%s-%s]   %d/%d"
          % (name, REG.fmt(pt, "round 1"), REG.fmt(lo, "round 1"), REG.fmt(hi, "round 1"), cnt, den))

REG.set_deliverable(OUT)
recipe = ("build_paper_level_kit.py's own per-paper flags, obtained by executing that script's "
          "computation prefix, so the cell shares agree with Table 3 by construction. Population: the "
          "papers for which the kit defines identification, which is those with at least one primary "
          "antibody, 1,190. Weighted by the sampling weights, with 2,000 stratified cluster "
          "replicates over the 28 field-by-cell strata and the kit's own seed; 'all fields' is the "
          "field-balanced mean.")
n = 0
for name, a, b in CELLS:
    pt, lo, hi, cnt, den = res[name]
    for suffix, v in (("", pt), ("_ci_low", lo), ("_ci_high", hi)):
        REG.emit(v, "results4:%s%s" % (name, suffix), source_file=KITPY,
                 selector="joint cell %s, weighted share over the 1,190 papers with a primary%s"
                          % (name, "" if suffix else "; unweighted count %d of %d" % (cnt, den)),
                 transform="round 1 percent", source_recipe=recipe); n += 1
    REG.emit(cnt, "results4:%s_count" % name, source_file=KITPY,
             selector="unweighted count of papers in joint cell %s, of %d" % (name, den),
             transform="integer", source_recipe=recipe); n += 1
pt, lo, hi, cnt, den = res["derived_identified_with_an_incomplete"]
for suffix, v in (("", pt), ("_ci_low", lo), ("_ci_high", hi)):
    REG.emit(v, "results4:derived_identified_with_an_incomplete%s" % suffix, source_file=KITPY,
             selector="among the %d papers identifying every primary, the weighted share with at "
                      "least one incomplete protocol" % den,
             transform="round 1 percent", source_recipe=recipe); n += 1
REG.emit(den, "results4:derived_denominator", source_file=KITPY,
         selector="papers identifying every primary, the denominator of the derived share",
         transform="integer", source_recipe=recipe); n += 1
REG.emit(c1190, "results4:margin_all_protocols_complete_on_1190", source_file=KITPY,
         selector="every protocol complete, weighted, on the 1,190 basis; Table 3 prints this on 1,200",
         transform="round 1 percent", source_recipe=recipe); n += 1

doc = ["Results 4: the within-paper cross-tabulation, on the 1,190 papers with a primary", "",
       "A-0206 item 1. Flags from build_paper_level_kit.py's own computation.", "",
       "%-42s %8s %-16s %10s" % ("cell", "weighted", "95% interval", "unweighted")]
for name, a, b in CELLS:
    pt, lo, hi, cnt, den = res[name]
    doc.append("%-42s %8s [%s-%s] %10s"
               % (name, REG.fmt(pt, "round 1 percent"), REG.fmt(lo, "round 1"), REG.fmt(hi, "round 1"),
                  "%d/%d" % (cnt, den)))
pt, lo, hi, cnt, den = res["derived_identified_with_an_incomplete"]
doc += ["", "derived: among papers identifying every primary, the share with an incomplete protocol",
        "   %s [%s-%s], denominator %d"
        % (REG.fmt(pt, "round 1 percent"), REG.fmt(lo, "round 1"), REG.fmt(hi, "round 1"), den), "",
        "margins beside Table 3",
        "   identifies every primary   computed %s   Table 3 %s"
        % (REG.fmt(bal(IDK, ALLP), "round 1 percent"), REG.fmt(float(t3[("identifies_every_primary","balanced")]), "round 1 percent")),
        "   fully reproducible         computed %s   Table 3 %s"
        % (REG.fmt(bal(FRK, ALLP), "round 1 percent"), REG.fmt(float(t3[("fully_reproducible","balanced")]), "round 1 percent")),
        "   every protocol complete    on 1,190 %s   on 1,200 %s   Table 3 %s, the 1,200 basis"
        % (REG.fmt(c1190, "round 1 percent"), REG.fmt(c1200, "round 1 percent"),
           REG.fmt(float(t3[("all_protocols_complete","balanced")]), "round 1 percent")), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows" % n)
