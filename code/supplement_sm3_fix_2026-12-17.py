# -*- coding: utf-8 -*-
"""S-M3 correction: policies.csv evidences 23 of the 47 journals the analysis treats as coded."""
import csv, importlib.util, io, json, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
POL = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "journal_policy", "policies.csv")
AUD = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "results-2026-09-26",
                   "journal_audit.json")
JRN = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                         "analysis-files-2026-09-29/journals.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/sm3_gap_2026-12-17.txt")
pj = {r["journal"] for r in csv.DictReader(io.open(POL, encoding="utf-8", errors="replace"))}
jr = list(csv.DictReader(io.open(JRN, encoding="utf-8", errors="replace")))
aud = json.load(io.open(AUD, encoding="utf-8"))["audit"]
coded = [r for r in jr if (r["policy_coded"] or "").strip() == "1"]
pap = lambda rs: sum(int(float(r["n_papers"] or 0)) for r in rs)
inpol = [r for r in coded if r["journal"] in pj]
notin = [r for r in coded if r["journal"] not in pj]
io.open(WORK, "w", encoding="utf-8").write(
    "coded %d (%d papers) | evidenced %d (%d papers) | unevidenced %d (%d papers)\n"
    "audit says coded %s, unretrieved %s\n"
    % (len(coded), pap(coded), len(inpol), pap(inpol), len(notin), pap(notin),
       aud.get("journals_coded_with_papers"), aud.get("papers_in_unretrieved_journals")))
print("working values: %s" % WORK)
if len(inpol) + len(notin) != len(coded):
    raise SystemExit("REFUSED: the split does not sum to the coded journals; see %s" % WORK)
print("   coded %d (%d papers) = evidenced %d (%d) + unevidenced %d (%d); audit's unretrieved = %s"
      % (len(coded), pap(coded), len(inpol), pap(inpol), len(notin), pap(notin),
         aud.get("papers_in_unretrieved_journals")))
REG.set_deliverable(SUP)
reg0 = {r["location"].split(":", 1)[1] for r in csv.DictReader(
        io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                encoding="utf-8")) if ":" in r["location"]}
rec = ("journals.csv for which journals the analysis treats as policy-coded and how many papers each "
       "carries; policies.csv for which journals have evidence rows; journal_audit.json for the "
       "audit's own counts.")
for slug, v, sel, src in (
        ("journals_treated_as_coded", len(coded),
         "journals with policy_coded = 1 in journals.csv", JRN),
        ("papers_in_coded_journals", pap(coded), "papers in those journals", JRN),
        ("journals_with_evidence", len(inpol),
         "of those, journals having rows in policies.csv", POL),
        ("papers_with_evidence", pap(inpol), "papers in those journals", JRN),
        ("journals_without_evidence", len(notin),
         "of those, journals having no row in policies.csv", POL),
        ("papers_without_evidence", pap(notin), "papers in those journals", JRN)):
    if "sm3:%s" % slug not in reg0:
        REG.emit(v, "sm3:%s" % slug, source_file=src, selector=sel, transform="integer",
                 source_recipe=rec)
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
               encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get("sm3:" + k, "-")
OLD = ("The coding is in `journal_policy/policies.csv`, one row a journal-and-item pair: "
       "**%s rows, %s journals, %s items**." % (g("rows"), g("journals"), g("items")))
NEW = ("The coding is in `journal_policy/policies.csv`, one row a journal-and-item pair: "
       "**%s rows, %s journals, %s items**, every journal carrying all %s items.\n\n"
       "**A limitation that a reader must know before using this file.** The analysis treats "
       "**%s journals** as policy-coded, covering **%s of the 1,200 papers**, and the Section 8 "
       "models use that coding. `policies.csv` carries evidence rows for **%s of those journals**, "
       "covering %s papers. For the remaining **%s journals and %s papers the coded values have no "
       "quotation, URL or capture date in this file.** `journal_audit.json` records "
       "`papers_in_unretrieved_journals` as 0, so the audit does not treat these journals as "
       "unretrieved; the evidence for them is simply not in the deposited policy file. Section 8's "
       "estimates should be read with that in mind, and Table S8's groups inherit the same coding."
       % (g("rows"), g("journals"), g("items"), g("items"),
          g("journals_treated_as_coded"), g("papers_in_coded_journals"),
          g("journals_with_evidence"), g("papers_with_evidence"),
          g("journals_without_evidence"), g("papers_without_evidence")))
txt = io.open(SUP, encoding="utf-8").read()
if OLD not in txt:
    raise SystemExit("REFUSED: could not find S-M3's opening sentence to correct")
txt = txt.replace(OLD, NEW)
OLDR = "Rows: `sm3:rows`, `sm3:journals`, `sm3:items`,"
NEWR = ("Rows: `sm3:rows`, `sm3:journals`, `sm3:items`, `sm3:journals_treated_as_coded`, "
        "`sm3:papers_in_coded_journals`, `sm3:journals_with_evidence`, `sm3:papers_with_evidence`, "
        "`sm3:journals_without_evidence`, `sm3:papers_without_evidence`,")
txt = txt.replace(OLDR, NEWR)
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(txt)
print("S-M3 corrected; supplement now %d bytes" % os.path.getsize(SUP))
