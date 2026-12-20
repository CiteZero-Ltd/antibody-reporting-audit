# -*- coding: utf-8 -*-
"""A-0205 item 3: the re-read as a measured correction, after reconciling 202 against 185.

The reconciliation is structural and comes from the list's own `why` column, not from a guess: the
202 papers are three strata, and the 17 absent from the comparison are exactly the blind30_all_reread
stratum, which no paper in the comparison belongs to. The blind arm is scored and adjudicated
separately, and nothing here opens its adjudication sheet. Values reach disk before any exit.
"""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
D = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "reread_v2", "full")
LST = os.path.join(D, "final_reread_list.csv")
CMP = os.path.join(D, "v1_v2_per_paper.csv")
OUT = os.path.join(HERE, "results_section_12_reread_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/results12_values_2026-12-17.txt")

lst = list(csv.DictReader(io.open(LST, encoding="utf-8", errors="replace")))
cmpr = list(csv.DictReader(io.open(CMP, encoding="utf-8", errors="replace")))
inc = {r["pmcid"] for r in cmpr}
miss = [r for r in lst if r["pmcid"] not in inc]
why_miss = collections.Counter(r["why"] for r in miss)
why_in = collections.Counter(r["why"] for r in lst if r["pmcid"] in inc)
print("A-0156 item 6: the columns used, with their values")
print("   list rows %d, comparison rows %d, absent %d" % (len(lst), len(cmpr), len(miss)))
print("   why, absent  : %s" % dict(why_miss))
print("   why, present : %s" % dict(why_in))
print("   changed      : %s" % dict(collections.Counter((r["changed"] or "").strip() for r in cmpr)))

def pair(s):
    s = (s or "").strip()
    if "->" not in s: return None
    a, b = s.split("->", 1)
    try: return int(a), int(b)
    except ValueError: return None
tot = {}
for c in ("primaries", "resolving_id", "dilution_stated"):
    ps = [pair(r.get(c)) for r in cmpr]
    ps = [p for p in ps if p]
    tot[c] = (sum(a for a, _ in ps), sum(b for _, b in ps), len(ps),
              sum(1 for a, b in ps if a != b))
ua = [r["pmcid"] for r in cmpr if (r.get("uses_antibody") or "").strip() == "yes->no"]
changed = [r for r in cmpr if (r["changed"] or "").strip() == "y"]
toks = collections.Counter()
for r in cmpr:
    for t in (r.get("what_changed") or "").strip().split(";"):
        if t: toks[t] += 1
io.open(WORK, "w", encoding="utf-8").write(
    "absent %s\nwhy_miss %s\nwhy_in %s\ntot %s\nua %s\nchanged %d\ntoks %s\n"
    % ([r["pmcid"] for r in miss], dict(why_miss), dict(why_in), tot, ua, len(changed), dict(toks)))
print("working values: %s" % WORK)

if len(miss) != 17 or len(cmpr) != 185 or len(lst) != 202:
    raise SystemExit("REFUSED: %d/%d/%d, expected 202/185/17; values in %s"
                     % (len(lst), len(cmpr), len(miss), WORK))
if set(why_miss) != {"blind30_all_reread"} or "blind30_all_reread" in why_in:
    raise SystemExit("REFUSED: the absent papers are not exactly the blind30 stratum, so the "
                     "reconciliation does not hold; values in %s" % WORK)
print("   the 17 absent are exactly the blind30_all_reread stratum, and no compared paper is in it")

print("\nwhat the re-read did to the measured fields")
for c, (a, b, n, ch) in tot.items():
    print("   %-16s v1 total %5d  v2 total %5d  net %+5d  papers moved %3d of %d" % (c, a, b, b - a, ch, n))
print("   uses_antibody yes->no: %d (%s)" % (len(ua), ", ".join(ua)))
print("   fields named in what_changed: %s" % dict(toks))

REG.set_deliverable(OUT)
recipe = ("v1_v2_per_paper.csv, one row per re-read paper with a usable v1/v2 pair, each measured "
          "field written as 'before->after'. The denominator is the 185 papers with a usable pair, "
          "which is the re-read list's 202 less the 17 of the blind30_all_reread stratum; that "
          "stratum is scored and adjudicated separately and has no ordinary pair in this file.")
n = 0
for key, val, sel in (
        ("reread_listed", len(lst), "rows in final_reread_list.csv"),
        ("reread_compared", len(cmpr), "rows in v1_v2_per_paper.csv, the papers with a usable pair"),
        ("reread_blind_stratum_absent", len(miss),
         "papers in the list whose why == blind30_all_reread, absent from the comparison by design"),
        ("reread_changed", len(changed), "papers whose changed column is y"),
        ("reread_unchanged", len(cmpr) - len(changed), "papers whose changed column is blank"),
        ("reread_uses_antibody_withdrawn", len(ua),
         "papers whose uses_antibody moved yes->no on the second reading")):
    REG.emit(val, "results12:%s" % key, source_file=CMP if key != "reread_listed" else LST,
             selector=sel, transform="integer", source_recipe=recipe); n += 1
REG.emit(100.0 * len(changed) / len(cmpr), "results12:reread_changed_share", source_file=CMP,
         selector="papers whose changed column is y, over the %d with a usable pair" % len(cmpr),
         transform="round 1 percent", source_recipe=recipe); n += 1
for c, (a, b, cnt, ch) in tot.items():
    for nm, val, sel in (("v1", a, "summed over the %d compared papers, first reading" % cnt),
                         ("v2", b, "summed over the %d compared papers, second reading" % cnt),
                         ("moved", ch, "papers whose %s differs between the readings" % c)):
        REG.emit(val, "results12:%s_%s" % (c, nm), source_file=CMP, selector=sel,
                 transform="integer", source_recipe=recipe); n += 1

doc = ["Results 12: the re-read as a measured correction", "",
       "A-0205 item 3. Source: %s" % os.path.relpath(CMP, SHARE), "",
       "reconciliation of the re-read list against the comparison",
       "   listed for re-reading                         %s" % REG.fmt(len(lst), "integer"),
       "   compared, with a usable v1/v2 pair            %s" % REG.fmt(len(cmpr), "integer"),
       "   blind30 stratum, adjudicated separately       %s" % REG.fmt(len(miss), "integer"), "",
       "what the second reading changed, over the %s compared" % REG.fmt(len(cmpr), "integer"),
       "   papers with any measured field moved          %s  (%s)"
       % (REG.fmt(len(changed), "integer"), REG.fmt(100.0 * len(changed) / len(cmpr), "round 1 percent")),
       "   papers with nothing moved                     %s" % REG.fmt(len(cmpr) - len(changed), "integer"),
       "   papers withdrawn as not staining              %s" % REG.fmt(len(ua), "integer"), ""]
for c, (a, b, cnt, ch) in tot.items():
    doc.append("   %-18s v1 %6s   v2 %6s   net %+d   papers moved %s"
               % (c, REG.fmt(a, "integer"), REG.fmt(b, "integer"), b - a, REG.fmt(ch, "integer")))
doc += ["", "fields named in what_changed: %s" % ", ".join("%s (%d)" % kv for kv in toks.most_common()), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows" % n)
