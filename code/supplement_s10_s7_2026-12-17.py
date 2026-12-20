# -*- coding: utf-8 -*-
"""A-0212 item 2 step 3: Tables S10 and S7."""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
STAR = os.path.join(ROOT, "20_starkrt_comparison", "output", "star_flags.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s10_s7_values_2026-12-17.txt")
reg = {r["location"].split(":", 1)[1]: r for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
       if ":" in r["location"]}
g = lambda k: reg[k]["number_as_printed"] if k in reg else "-"
# ---------------- S10 ----------------
EST = [("steps_specified_per_paper_mean_inherited", "Per paper, inherited evidence"),
       ("steps_specified_per_paper_mean_own_evidence", "Per paper, own evidence only"),
       ("steps_specified_per_protocol_mean_own_evidence", "Per protocol, own evidence only"),
       ("steps_specified_pooled_slots_inherited", "Pooled slots, inherited evidence"),
       ("steps_specified_pooled_slots_own_evidence", "Pooled slots, own evidence only")]
FLD = [("cancer", "Cancer"), ("immunology", "Immunology"), ("neuroscience", "Neuroscience"),
       ("balanced", "All fields")]
need = ["section10:%s_%s" % (k, f) for k, _ in EST for f, _ in FLD] + \
       ["section10:steps_specified_range_%s_%s" % (f, e) for f, _ in FLD for e in ("low", "high")]
miss10 = [k for k in need if k not in reg]
# ---------------- S7 ----------------
st = list(csv.DictReader(io.open(STAR, encoding="utf-8", errors="replace")))
T = lambda v: str(v).strip() in ("1", "1.0", "True", "true")
grp = collections.Counter((T(r["krt"]), T(r["star"])) for r in st)
both, krt_only = grp[(True, True)], grp[(True, False)]
star_only, neither = grp[(False, True)], grp[(False, False)]
io.open(WORK, "w", encoding="utf-8").write(
    "S10 missing %s\nS7 star_flags rows %d | both %d krt_only %d star_only %d neither %d\n"
    % (miss10, len(st), both, krt_only, star_only, neither))
print("working values: %s" % WORK)
if miss10:
    raise SystemExit("REFUSED: S10 needs %d register rows that are absent: %s; values in %s"
                     % (len(miss10), miss10[:3], WORK))
if both + krt_only + star_only + neither != len(st):
    raise SystemExit("REFUSED: the four S7 groups do not sum to the star_flags rows; values in %s" % WORK)
for nm, got, key in (("krt_with_star", both, "krtcomp:krt_with_star"),
                     ("krt_without_star", krt_only, "krtcomp:krt_without_star"),
                     ("star_without_krt", star_only, "krtcomp:star_without_krt")):
    if key in reg and reg[key]["number_as_printed"].replace(",", "") != str(got):
        raise SystemExit("REFUSED: recomputing %s from star_flags gives %d; see %s" % (nm, got, WORK))
print("   S7 four groups: both %d, table only %d, methods only %d, neither %d (sum %d)"
      % (both, krt_only, star_only, neither, len(st)))
REG.set_deliverable(SUP)
n = 0
if "s7:neither" not in reg:
    REG.emit(neither, "s7:neither", source_file=STAR,
             selector="star_flags rows with krt=0 and star=0", transform="integer",
             source_recipe="star_flags.csv, the four combinations of the krt and star markers; the "
                           "other three combinations already carry krtcomp rows.")
    n += 1
if "s7:papers" not in reg:
    REG.emit(len(st), "s7:papers", source_file=STAR, selector="all rows of star_flags.csv",
             transform="integer", source_recipe="star_flags.csv, one row a paper.")
    n += 1
print("emitted %d rows" % n)
reg = {r["location"].split(":", 1)[1]: r for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
       if ":" in r["location"]}
lines = ["", "### Table S10. Robustness: every estimator of protocol steps specified", "",
         "The five estimators behind Figure S1, in full. Each pairs a unit of analysis with an "
         "evidence rule. Per protocol with inherited evidence is not estimated, so there are five "
         "rather than six. The final row is the span between the lowest and the highest estimator for "
         "that field, which is the whole of the sensitivity to this choice.", "",
         "| Estimator | Cancer | Immunology | Neuroscience | All fields |", "|---|---|---|---|---|"]
for k, lab in EST:
    lines.append("| %s | %s | %s | %s | %s |" % tuple([lab] + [g("section10:%s_%s" % (k, f))
                                                               for f, _ in FLD]))
lines.append("| **Span, lowest to highest** | %s |" % " | ".join(
    "%s to %s" % (g("section10:steps_specified_range_%s_low" % f),
                  g("section10:steps_specified_range_%s_high" % f)) for f, _ in FLD))
lines += ["", "All figures are percentages of protocol steps specified. The ordering of the fields is "
          "the same under every estimator.", "",
          "Rows: the 28 `section10:` rows. Figure S1 is drawn from these same rows.", "",
          "Sources: `11_manual_check/validation/scoring/paper_weighted_measures_ci_2026-12-04.csv`.", "",
          "### Table S7. Key Resources Table and STAR Methods, four groups", "",
          "Every paper falls into exactly one of four groups, and the four sum to the %s papers."
          % g("s7:papers"), "",
          "| Group | Papers |", "|---|---|",
          "| Key Resources Table and STAR Methods both | %s |" % g("krtcomp:krt_with_star"),
          "| Key Resources Table only | %s |" % g("krtcomp:krt_without_star"),
          "| STAR Methods only | %s |" % g("krtcomp:star_without_krt"),
          "| Neither | %s |" % g("s7:neither"), "",
          "The concentration in one journal is worth stating plainly: eLife contributes %s of the %s "
          "papers carrying a Key Resources Table, and **all %s of those eLife papers carry the table "
          "without STAR Methods**, out of %s eLife papers in the corpus. The Key Resources Table is "
          "therefore close to a single journal's house format in this corpus rather than a "
          "field-wide practice, and Section 7 should not be read as evidence of broad adoption."
          % (g("krtcomp:elife_in_the_111"), both + krt_only, g("krtcomp:elife_table_only"),
             g("krtcomp:elife_in_the_1200")), "",
          "Rows: `krtcomp:krt_with_star`, `krtcomp:krt_without_star`, `krtcomp:star_without_krt`, "
          "`s7:neither`, `s7:papers`, `krtcomp:elife_in_the_111`, `krtcomp:elife_table_only`, "
          "`krtcomp:elife_in_the_1200`.", "",
          "Sources: `20_starkrt_comparison/output/star_flags.csv`.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S10 and S7 appended; supplement now %d bytes" % os.path.getsize(SUP))
