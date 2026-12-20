# -*- coding: utf-8 -*-
"""A-0212 item 2: Table S8, reporting by journal group and by journal, with n and no ranking.

Per-paper flags are taken from build_paper_level_kit.py's own computation, by executing the prefix of
that script up to the line that starts the bootstrap, so the measures are the ones behind Table 3.
Journals are listed alphabetically within their group: A-0207 asks for no ranking.
"""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
KIT = os.path.join(HERE, "build_paper_level_kit.py")
C = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29")
JRN, PAP = os.path.join(C, "journals.csv"), os.path.join(C, "papers.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s8_values_2026-12-17.txt")
src = io.open(KIT, encoding="utf-8").read()
cut = src.index("\ndraws = [[")
ns = {"__name__": "kit_prefix", "__file__": KIT}
exec(compile(src[:cut], KIT, "exec"), ns)
stat = ns["stat"]
ident = stat[("identifies_every_primary", "per-paper")]
repro = stat[("fully_reproducible", "per-paper")]
pap = {r["paper_id"]: r for r in csv.DictReader(io.open(PAP, encoding="utf-8", errors="replace"))
       if r["qualifying"] == "1"}
jr = {r["journal"]: r for r in csv.DictReader(io.open(JRN, encoding="utf-8", errors="replace"))}
LAB = {"required": "Requires identification", "encouraged": "Encourages identification",
       "mentioned_no_requirement": "Mentions it, does not require it",
       "not_found": "No identification policy found", "": "Policy not coded"}
ORD = ["required", "encouraged", "mentioned_no_requirement", "not_found", ""]
rows, miss = [], 0
for pid, r in pap.items():
    if pid not in ident or pid not in repro: miss += 1; continue
    j = jr.get(r["journal"])
    rows.append((r["journal"], (j["pol_antibody_identification"] or "").strip() if j else "",
                 1 if ident[pid] else 0, 1 if repro[pid] else 0))
noflag = {pid for pid in pap if pid not in ident or pid not in repro}
# the kit gates on two conditions: at least one protocol carrying a scorable step (nprot), and at
# least one primary antibody (prim). all_protocols_complete is stored whenever nprot holds, so a
# paper carrying it but no identification flag has protocols and no primary; a paper carrying
# neither has no protocol with a single scorable step.
apc = stat[("all_protocols_complete", "per-paper")]
no_step = {pid for pid in noflag if pid not in apc}
no_primary = {pid for pid in noflag if pid in apc}
io.open(WORK, "w", encoding="utf-8").write(
    "kit papers %d | qualifying %d | listed %d | no flag %d | no scorable step %d | no primary %d\n%s\n%s\n"
    % (len(ident), len(pap), len(rows), len(noflag), len(no_step), len(no_primary),
       sorted(no_step), sorted(no_primary)))
print("working values: %s" % WORK)
print("   qualifying %d | without a flag %d = no scorable step %d + no primary antibody %d"
      % (len(pap), len(noflag), len(no_step), len(no_primary)))
if len(no_step) + len(no_primary) != len(noflag):
    raise SystemExit("REFUSED: the two reasons do not account for the unflagged papers; see %s" % WORK)
if len(rows) != len(pap) - len(noflag):
    raise SystemExit("REFUSED: %d rows against %d qualifying less %d unflagged; values in %s"
                     % (len(rows), len(pap), len(noflag), WORK))
byg = collections.defaultdict(lambda: [0, 0, 0, set()])
byj = collections.defaultdict(lambda: [0, 0, 0])
for j, g, i, p in rows:
    byg[g][0] += 1; byg[g][1] += i; byg[g][2] += p; byg[g][3].add(j)
    byj[j][0] += 1; byj[j][1] += i; byj[j][2] += p
if sum(v[0] for v in byg.values()) != len(rows):
    raise SystemExit("REFUSED: the group split does not sum to the papers; values in %s" % WORK)
print("   groups: %s" % {LAB[g]: byg[g][0] for g in ORD if g in byg})
REG.set_deliverable(SUP)
recipe = ("per-paper flags from build_paper_level_kit.py, executed up to the line that begins the "
          "bootstrap so the flags are the ones behind Table 3; papers.csv for each paper's journal; "
          "journals.csv for pol_antibody_identification, the grouping variable Section 8 uses. "
          "Percentages are unweighted counts within the group or journal, not population estimates.")
R0 = {r["location"].split(":", 1)[1] for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript",
     "numbers_register_2026-12-12.csv"), encoding="utf-8")) if ":" in r["location"]}
n = 0
if "s8:papers_with_a_measure" not in {"s8:" + x for x in R0}:
    REG.emit(len(rows), "s8:papers_with_a_measure",
             source_file=PAP, selector="qualifying papers carrying at least one primary antibody, so "
             "having an identification and a reproducibility measure", transform="integer",
             source_recipe=recipe); n += 1
if "s8:papers_without_a_measure" not in {"s8:" + x for x in R0}:
    REG.emit(len(noflag), "s8:papers_without_a_measure",
             source_file=KIT, selector="qualifying papers the kit does not score: no protocol "
             "carrying a scorable step, or no primary antibody", transform="integer",
             source_recipe=recipe); n += 1
for slug, val, sel in (("papers_no_scorable_step", len(no_step),
                        "of those, papers whose protocols carry no scorable step at all"),
                       ("papers_no_primary", len(no_primary),
                        "of those, papers with protocols but no primary antibody")):
    if slug not in R0:
        REG.emit(val, "s8:" + slug, source_file=KIT, selector=sel, transform="integer",
                 source_recipe=recipe); n += 1
for g in ORD:
    if g not in byg: continue
    tot, i, p, js = byg[g]
    for suf, val, sel, tr in (("journals", len(js), "journals in the group", "integer"),
                              ("papers", tot, "qualifying papers in the group", "integer"),
                              ("identifies_pct", 100.0 * i / tot,
                               "unweighted percentage identifying every primary", "round 1"),
                              ("reproducible_pct", 100.0 * p / tot,
                               "unweighted percentage fully reproducible", "round 1")):
        slug = "s8:%s_%s" % (g or "not_coded", suf)
        if slug.split(":", 1)[1] not in R0:
            REG.emit(val, slug, source_file=PAP if suf == "papers" else
                     (JRN if suf == "journals" else KIT), selector="%s, %s" % (sel, LAB[g]),
                     transform=tr, source_recipe=recipe); n += 1
print("emitted %d group rows" % n)
R = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
     io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"), encoding="utf-8"))
     if ":" in r["location"]}
g_ = lambda k: R.get("s8:" + k, "-")
lines = ["", "### Table S8. Reporting by journal group and by journal", "",
         "The kit scores %s of the 1,200 qualifying papers. The other %s are outside this table for "
         "two reasons it records separately: %s have no primary antibody, so the identification "
         "measure has no denominator, and %s have protocols none of whose steps are scorable, so "
         "there is nothing to score. Both gates are the kit's own, and they are the reason the "
         "paper-level denominator is %s rather than 1,200."
         % (g_("papers_with_a_measure"), g_("papers_without_a_measure"), g_("papers_no_primary"),
            g_("papers_no_scorable_step"), g_("papers_with_a_measure")), "",
         "Journals are grouped by `pol_antibody_identification`, the policy variable the Section 8 "
         "models use, and are listed **alphabetically within each group: this table is not a ranking** "
         "and should not be read as one. Every percentage here is an unweighted count within the group "
         "or the journal, not a population estimate; the weighted estimates are in Table 3 and the "
         "models in Table S6. Most journals contribute about twenty papers, so a single-journal "
         "percentage moves by roughly five points per paper and the n column should be read first.", "",
         "| Group | Journals | Papers | Identifies every primary | Fully reproducible |",
         "|---|---|---|---|---|"]
for g in ORD:
    if g not in byg: continue
    k = g or "not_coded"
    lines.append("| %s | %s | %s | %s%% | %s%% |" % (LAB[g], g_("%s_journals" % k), g_("%s_papers" % k),
                                                     g_("%s_identifies_pct" % k),
                                                     g_("%s_reproducible_pct" % k)))
lines += ["", "#### By journal", "",
          "| Journal | Group | Papers | Identifies every primary | Fully reproducible |",
          "|---|---|---|---|---|"]
for g in ORD:
    if g not in byg: continue
    for j in sorted(byg[g][3], key=lambda s: s.lower()):
        tot, i, p = byj[j]
        lines.append("| %s | %s | %d | %d of %d | %d of %d |" % (j, LAB[g], tot, i, tot, p, tot))
lines += ["", "Counts rather than percentages in the per-journal panel, deliberately: at these "
          "denominators a percentage invites a comparison the data cannot carry.", "",
          "Rows: `s8:<group>_journals`, `s8:<group>_papers`, `s8:<group>_identifies_pct` and "
          "`s8:<group>_reproducible_pct` for each of the %d groups. Per-journal cells are counts read "
          "from the sources below." % len([g for g in ORD if g in byg]), "",
          "Sources: `00_CONTROL/build_paper_level_kit.py` for the per-paper flags; "
          "`analysis-files-2026-09-29/papers.csv` for each paper's journal; "
          "`analysis-files-2026-09-29/journals.csv` for the policy grouping.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S8 appended: %d journals in %d groups; supplement now %d bytes"
      % (len(byj), len([g for g in ORD if g in byg]), os.path.getsize(SUP)))
