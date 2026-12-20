# -*- coding: utf-8 -*-
"""A-0212 item 2 step 3: Tables S12 and S13."""
import csv, importlib.util, io, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SC = os.path.join(ROOT, "11_manual_check", "validation", "scoring")
BJ = os.path.join(SC, "_blind30_structure.json")
AUD = os.path.join(SC, "batch1_audit_items.csv")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s12_s13_values_2026-12-17.txt")
if not os.path.exists(AUD):
    for root, _, fs in os.walk(os.path.join(ROOT, "11_manual_check")):
        if "batch1_audit_items.csv" in fs:
            AUD = os.path.join(root, "batch1_audit_items.csv"); break
bj = json.load(io.open(BJ, encoding="utf-8"))
aud = list(csv.DictReader(io.open(AUD, encoding="utf-8", errors="replace")))
reg = {r["location"].split(":", 1)[1]: r for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
       if ":" in r["location"]}
g = lambda k: reg[k]["number_as_printed"] if k in reg else "-"
io.open(WORK, "w", encoding="utf-8").write("blind30 %s\naudit rows %d, columns %s\n"
                                           % (bj, len(aud), list(aud[0]) if aud else []))
print("working values: %s" % WORK)
for k in ("papers", "pairs", "items", "frame", "artefacts"):
    if k not in bj:
        raise SystemExit("REFUSED: _blind30_structure.json has no %r; values in %s" % (k, WORK))
if not aud:
    raise SystemExit("REFUSED: batch1_audit_items.csv is empty at %s; values in %s" % (AUD, WORK))
alt = sum(1 for r in aud if r.get("item_type") == "antibody_table"
          and (r.get("planted_shown_value") or "").strip())
bl = sum(1 for r in aud if r.get("item_type") == "antibody_table"
         and not (r.get("planted_shown_value") or "").strip())
pr = sum(1 for r in aud if r.get("item_type") == "protocol_step")
print("   blind30: %s | audit rows %d = altered %d + blanked %d + protocol %d"
      % (bj, len(aud), alt, bl, pr))
if alt + bl + pr != len(aud):
    raise SystemExit("REFUSED: the three item types do not account for the %d audit rows; values in %s"
                     % (len(aud), WORK))
REG.set_deliverable(SUP)
n = 0
for slug, val, src, sel, rec in (
        ("s12:frame", bj["frame"], BJ, "frame",
         "_blind30_structure.json, the structure of the blind comparison."),
        ("s12:artefacts", bj["artefacts"], BJ, "artefacts",
         "_blind30_structure.json, the structure of the blind comparison."),
        ("s13:planted_items_total", len(aud), AUD, "all rows of batch1_audit_items.csv",
         "batch1_audit_items.csv, one row a planted item.")):
    if slug.split(":", 1)[1] not in {k.split(":", 1)[1] for k in reg}:
        REG.emit(val, slug, source_file=src, selector=sel, transform="integer", source_recipe=rec)
        n += 1
print("emitted %d rows" % n)
reg = {r["location"].split(":", 1)[1]: r for r in csv.DictReader(io.open(REGCSV, encoding="utf-8"))
       if ":" in r["location"]}
lines = ["", "### Table S12. The blind comparison, in full", "",
         "Two readers worked the same papers without sight of each other's extraction. The table is "
         "the structure of that comparison; the adjudication sheet itself is not reproduced here.", "",
         "| Quantity | Count |", "|---|---|",
         "| Papers read blind by both readers | %s |" % g("validation:blind_papers"),
         "| Frame the papers were drawn from | %s |" % g("s12:frame"),
         "| Field-by-field pairs compared | %s |" % g("validation:blind_pairs"),
         "| Pairs that disagreed and went to adjudication | %s |" % g("validation:blind_items_adjudicated"),
         "| Disagreements traced to an artefact of the extraction rather than a reading | %s |"
         % g("s12:artefacts"), "",
         "The number that matters is the third against the fourth: %s of the %s compared pairs needed "
         "adjudication, and %s of those were artefacts rather than genuine differences of reading. "
         "The remaining pairs agreed without intervention."
         % (g("validation:blind_items_adjudicated"), g("validation:blind_pairs"),
            g("s12:artefacts")), "",
         "Rows: `validation:blind_papers`, `s12:frame`, `validation:blind_pairs`, "
         "`validation:blind_items_adjudicated`, `s12:artefacts`.", "",
         "Sources: `11_manual_check/validation/scoring/_blind30_structure.json`.", "",
         "### Table S13. The batch 1 planted-error audit", "",
         "Known errors were planted in a batch of papers and the extraction was run without knowing "
         "which items carried them, to test whether the pipeline would surface them.", "",
         "| Planted item | Count |", "|---|---|",
         "| Papers in the effective batch | %s |" % g("validation:batch1_papers"),
         "| Antibody-table values altered | %s |" % g("validation:batch1_values_altered"),
         "| Antibody-table values blanked | %s |" % g("validation:batch1_values_blanked"),
         "| Protocol-step items | %s |" % g("validation:batch1_protocol_items"),
         "| **Planted items in all** | **%s** |" % g("s13:planted_items_total"), "",
         "The three item types are disjoint and account for every row of the audit file, which the "
         "building script refuses to proceed without. Altering a value and blanking one test "
         "different things: an altered value should be reported as the paper states it, wrong, while "
         "a blanked one should be reported as absent, so the two together separate a transcription "
         "failure from a silent invention.", "",
         "Rows: `validation:batch1_papers`, `validation:batch1_values_altered`, "
         "`validation:batch1_values_blanked`, `validation:batch1_protocol_items`, "
         "`s13:planted_items_total`.", "",
         "Sources: `11_manual_check/validation/scoring/batch1_papers_effective_36.txt` and "
         "`batch1_audit_items.csv`.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S12 and S13 appended; supplement now %d bytes" % os.path.getsize(SUP))
