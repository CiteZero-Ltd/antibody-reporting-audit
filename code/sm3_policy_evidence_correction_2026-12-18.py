# -*- coding: utf-8 -*-
"""Correct S-M3: the neuroscience policy coding exists. My 17 Dec negative was wrong.

The second root of that search was mis-specified, so it covered nothing. The coding for the other 24
journals is in journal_audit/neuro/policies_g*.csv on the corpus mount, and load_policies() in
journal_audit_recompute.py has always read it. This re-measures the evidence over both sources,
withdraws the two rows that are now false, and rewrites S-M3's limitation paragraph.
"""
import csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
POL = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "journal_policy", "policies.csv")
NEU = os.path.expanduser("~/mnt/startup/manuscript-corpus/journal_audit/neuro")
JRN = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                         "analysis-files-2026-09-29/papers.csv")
JCSV = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                          "analysis-files-2026-09-29/journals.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WDR = os.path.join(ROOT, "12_manuscript", "register_withdrawn_2026-12-16.csv")
WORK = os.path.expanduser("~/b15/sm3_correction_2026-12-18.txt")
base = list(csv.DictReader(io.open(POL, encoding="utf-8", errors="replace")))
neu = []
nfiles = []
for f in sorted(os.listdir(NEU)):
    if f.startswith("policies_g") and f.endswith(".csv"):
        nfiles.append(f)
        neu += list(csv.DictReader(io.open(os.path.join(NEU, f), encoding="utf-8", errors="replace")))
allrows = base + neu
jr = list(csv.DictReader(io.open(JCSV, encoding="utf-8", errors="replace")))
coded = {r["journal"]: int(float(r["n_papers"] or 0)) for r in jr
         if (r["policy_coded"] or "").strip() == "1"}
ev = {r["journal"] for r in allrows}
io.open(WORK, "w", encoding="utf-8").write(
    "policies.csv rows %d journals %d | neuro files %d rows %d journals %d\n"
    "coded %d | evidenced %d | still unevidenced %s\n"
    % (len(base), len({r["journal"] for r in base}), len(nfiles), len(neu),
       len({r["journal"] for r in neu}), len(coded), len(set(coded) & ev),
       sorted(set(coded) - ev)))
print("working values: %s" % WORK)
unev = sorted(set(coded) - ev)
print("   policies.csv: %d journals | neuro files: %d files, %d journals"
      % (len({r["journal"] for r in base}), len(nfiles), len({r["journal"] for r in neu})))
print("   journals treated as coded: %d | now evidenced: %d | still unevidenced: %d"
      % (len(coded), len(set(coded) & ev), len(unev)))
if unev:
    raise SystemExit("REFUSED: %d coded journals still have no evidence rows: %s; see %s"
                     % (len(unev), unev[:5], WORK))
nz = lambda k, rs: sum(1 for r in rs if (r.get(k) or "").strip())
req = [r for r in allrows if r.get("status") == "required"]
# ---- withdraw the two rows that are now false ----
regrows = list(csv.DictReader(io.open(REGCSV, encoding="utf-8")))
kill = {"sm3:journals_without_evidence", "sm3:papers_without_evidence"}
keep, gone = [], []
for r in regrows:
    loc = r["location"].split(":", 1)[1] if ":" in r["location"] else ""
    (gone if loc in kill else keep).append(r)
if len(gone) != len(kill):
    raise SystemExit("REFUSED: expected %d rows to withdraw, found %d; see %s"
                     % (len(kill), len(gone), WORK))
wd = list(csv.DictReader(io.open(WDR, encoding="utf-8-sig")))
wcols = list(wd[0]) if wd else list(regrows[0]) + ["withdrawn_because", "superseded_by"]
for r in gone:
    d = dict(r)
    d["withdrawn_because"] = ("false: the coding for these journals exists in "
                              "journal_audit/neuro/policies_g*.csv on the corpus mount. The search "
                              "that reported it missing mis-specified its second root and so "
                              "covered nothing.")
    d["superseded_by"] = "supplement_v1_2026-12-17.md:sm3:journals_with_evidence"
    wd.append(d)
buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=wcols, lineterminator="\n")
w.writeheader()
for r in wd: w.writerow({k: r.get(k, "") for k in wcols})
with GUARD.open_for_write(WDR, "w", encoding="utf-8-sig") as f:
    f.write(buf.getvalue())
buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=list(regrows[0]), lineterminator="\n")
w.writeheader()
for r in keep: w.writerow(r)
with GUARD.open_for_write(REGCSV, "w", encoding="utf-8") as f:
    f.write(buf.getvalue())
print("   withdrew %d rows; register now %d, withdrawn file %d" % (len(gone), len(keep), len(wd)))
# ---- emit the corrected measures ----
REG.set_deliverable(SUP)
rec = ("policies.csv together with the nine journal_audit/neuro/policies_g*.csv files, which "
       "load_policies() in journal_audit_recompute.py reads as one set; journals.csv for which "
       "journals the analysis treats as coded and how many papers each carries.")
have = {r["location"].split(":", 1)[1] for r in keep if ":" in r["location"]}
for slug, v, sel, src, tr in (
        ("evidence_rows_total", len(allrows), "policy rows across both sources", POL, "integer"),
        ("evidence_rows_neuro", len(neu), "of those, rows in the neuroscience files", POL, "integer"),
        ("evidence_files_neuro", len(nfiles), "neuroscience policy files", POL, "integer"),
        ("journals_with_evidence_merged", len(set(coded) & ev),
         "coded journals having evidence rows across both sources", POL, "integer"),
        ("quote_rows", nz("quote", allrows), "rows carrying a quotation", POL, "integer"),
        ("url_rows", nz("url", allrows), "rows carrying a URL", POL, "integer"),
        ("date_rows", nz("page_updated", allrows), "rows carrying the page's update date", POL,
         "integer"),
        ("required_rows", len(req), "rows whose status is required", POL, "integer"),
        ("required_quoted", sum(1 for r in req if (r.get("quote") or "").strip()),
         "of those, rows carrying a quotation", POL, "integer")):
    if "sm3:%s" % slug not in have:
        REG.emit(v, "sm3:%s" % slug, source_file=src, selector=sel, transform=tr, source_recipe=rec)
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(REGCSV, encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get("sm3:" + k, "-")
print("   merged: %s rows, %s quoted, %s with a URL, required %s of which %s quoted"
      % (g("evidence_rows_total"), g("quote_rows"), g("url_rows"), g("required_rows"),
         g("required_quoted")))
io.open(os.path.expanduser("~/b15/sm3_corr_payload.txt"), "w", encoding="utf-8").write(
    "%s|%s|%s|%s|%s|%s|%s|%s" % (g("evidence_rows_total"), g("evidence_rows_neuro"),
    g("evidence_files_neuro"), g("journals_with_evidence_merged"), g("quote_rows"),
    g("url_rows"), g("required_rows"), g("required_quoted")))
print("payload written for the S-M3 rewrite")
