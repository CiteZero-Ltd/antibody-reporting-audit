# -*- coding: utf-8 -*-
"""A-0207 / A-0213 item 2: S-M2, coding rules and the scoring kit."""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
V04 = os.path.join(SHARE, "FROM_AMIT", "manuscript_sources", "manuscript_v0.4_2026-12-10.md")
DRV = os.path.join(ROOT, "11_manual_check", "form", "derivation_rules_v3.md")
KIT = os.path.join(HERE, "build_paper_level_kit.py")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WORK = os.path.expanduser("~/b15/sm2_values_2026-12-17.txt")
v04 = io.open(V04, encoding="utf-8", errors="replace").read()
m = re.search(r"ruling 38 removed ([\d,]+) non-antibody reagents", v04)
if not m:
    raise SystemExit("REFUSED: v0.4 no longer states what ruling 38 removed; not writing it from memory")
removed = int(m.group(1).replace(",", ""))
drv = io.open(DRV, encoding="utf-8", errors="replace").read()
heads = [h.strip() for h in re.findall(r"^##\s+(.+)$", drv, re.M)]
kit = io.open(KIT, encoding="utf-8", errors="replace").read()
ess = re.search(r"ESS\s*=\s*\{(.*?)\}\s*\n", kit, re.S)
techs = sorted(set(re.findall(r'"(WB|IHC|IF|ICC|FACS)"\s*:', ess.group(1)))) if ess else []
io.open(WORK, "w", encoding="utf-8").write("ruling38 removed %d\nheadings %d\nESS techniques %s\n"
                                           % (removed, len(heads), techs))
print("working values: %s" % WORK)
if not heads or not techs:
    raise SystemExit("REFUSED: could not read the derivation rules' sections or the kit's essential-"
                     "step table; see %s" % WORK)
print("   ruling 38 removed %d reagents | derivation rules: %d sections | essential-step table: %s"
      % (removed, len(heads), techs))
reg0 = {r["location"].split(":", 1)[1] for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
        if ":" in r["location"]}
REG.set_deliverable(SUP)
if "sm2:ruling38_reagents_removed" not in reg0:
    REG.emit(removed, "sm2:ruling38_reagents_removed", source_file=V04,
             selector="the clause in v0.4 giving what ruling 38 removed", transform="integer",
             source_recipe="manuscript v0.4, read by pattern in this run.")
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get(k, "-")
lines = ["", "## S-M2. Coding rules and the scoring kit", "",
         "### The derivation rules", "",
         "Coding followed one versioned document, `derivation_rules_v3.md`, approved before the "
         "analysis. It fixes, in %d sections: which steps are asked for a given technique; the code "
         "each asked step takes; the protocol-level fields asked directly; the aggregate columns "
         "computed per protocol; the antibody identification levels; the non-qualifying reasons; the "
         "supplement status; and how detection is derived as two codes from the same five facts. It "
         "also records two things that were dropped, the antibody-to-protocol link and part of the "
         "earlier export format, so the rules document what was decided against as well as for." % len(heads), "",
         "### Ruling 38: what counts as a reagent to score", "",
         "Ruling 38 removed **%s non-antibody reagents** from the scoring set. This is the ruling "
         "that makes the identification measure a measure of antibodies rather than of everything "
         "listed in a reagent table: dyes, ligands, specimens and other materials appear in antibody "
         "tables and are not antibodies." % g("sm2:ruling38_reagents_removed"), "",
         "### The two gates, and why the denominator is 1,190", "",
         "A paper is scored only if it has **at least one primary antibody** and **at least one "
         "protocol carrying a scorable step**. Ten of the 1,200 qualifying papers fail the first "
         "gate: six have no reagent rows at all, and four have rows the `role` column calls primary "
         "whose reagent class is not an antibody.", "",
         "| Paper | Class of its primaries |", "|---|---|",
         "| PMC10291268 | `other` |",
         "| PMC10985061 | `other`, `labelled_ligand` |",
         "| PMC11141242 | `patient_specimen` |",
         "| PMC11628921 | `viability_dye` |", "",
         "The deposited `antibodies.csv` has no `reagent_class` column, so the deposit carries a "
         "second file that adds it; filtering `role=primary` and `reagent_class=antibody` there "
         "returns the 1,190. Table S8 gives the gates again beside the measures they govern.", "",
         "### The autoantibody rule", "",
         "Where a paper's primary reagent is a patient specimen containing autoantibodies rather "
         "than a catalogued antibody, that reagent is not identifiable in the sense the measure "
         "intends. **The rule is disclosed and not applied.** Applying it was tested first: of the "
         "papers it reaches, one was already counted, and of those not counted, two currently pass "
         "identification and none passes full reproducibility, so applying it could not move the "
         "fully reproducible figure at all. One of the papers it reaches, PMC11141242, is outside "
         "the 1,190 already, its primaries being patient specimens.", "",
         "### Dilution: counted", "",
         "The dilution measure is **counted**: a dilution is specified when an amount is given in "
         "one of the ten accepted forms set out in the coding rules. A dilution stated without an "
         "amount a reader could use, including one given only in a native unit, is not counted as "
         "specified; Table S16 reports how often that happens rather than folding it into the "
         "dilution figure.", "",
         "### Inheritance: \"as described above\"", "",
         "A step described once and referred back to is **credited** where the reference is explicit. "
         "A paper that writes out a wash in its first protocol and then refers to it is not penalised "
         "in the second. The robustness of this choice is the inherited-against-own-evidence contrast "
         "in Table S10 and Figure S1, which is the largest single source of estimator spread in the "
         "paper.", "",
         "### Essential steps", "",
         "Not every step counts against every technique. The kit holds an essential-step table for "
         "%s, and two steps are conditional rather than fixed: a secondary incubation is essential "
         "only where the primary needs one, which for flow cytometry means an unconjugated or "
         "biotinylated primary, and antigen retrieval is essential only for IHC, IF and ICC and only "
         "where the preparation calls for it. Table S5 shows how much of the September rule's "
         "completeness rests on a step not being mentioned at all." % ", ".join(techs), "",
         "### The two Measures rules", "",
         "Completeness is reported under both rules throughout, never one alone. **The September "
         "rule** counts a step as met when the paper does not mention it, which was the rule defined "
         "on 29 September before the analysis. **The all-steps rule** requires every essential step "
         "to be specified. The two are given side by side in Tables S2 and S3 because the difference "
         "between them is itself a finding: it measures how much of the reported completeness rests "
         "on silence.", "",
         "Rows: `sm2:ruling38_reagents_removed`. The gates, the four papers and the autoantibody "
         "counts are given in Table S8 and in the deposit README with their own rows.", "",
         "Sources: `11_manual_check/form/derivation_rules_v3.md`; "
         "`FROM_AMIT/manuscript_sources/manuscript_v0.4_2026-12-10.md` for ruling 38; "
         "`00_CONTROL/build_paper_level_kit.py` for the essential-step table and both gates; "
         "`10_antibody_reporting_audit/scripts/build_pack_0929.py` for the scoring kit.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S-M2 appended; supplement now %d bytes" % os.path.getsize(SUP))
