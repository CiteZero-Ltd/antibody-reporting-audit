# -*- coding: utf-8 -*-
"""A-0214 item 1: the PMC10579373 check, in one pass, with the roots stated."""
import csv, importlib.util, io, json, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
MC = os.path.expanduser("~/mnt/startup/manuscript-corpus")
SNAP = os.path.join(MC, "snapshots", "2026-09-26-final", "cancer", "papers.jsonl")
DRAW = os.path.join(MC, "Claude outputs", "cancer_drawn_pmcids.json")
PAP = os.path.join(MC, "Claude outputs", "analysis-files-2026-09-29", "papers.csv")
LOG = os.path.join(MC, "reading", "cancer_final", "final_topup_log.csv")
WORK = os.path.expanduser("~/b15/pmc10579373_2026-12-17.txt")
PID = "PMC10579373"
rec = None
for l in io.open(SNAP, encoding="utf-8", errors="replace"):
    if PID in l:
        r = json.loads(l)
        if (r.get("ids") or {}).get("pmcid") == PID: rec = r; break
if rec is None:
    raise SystemExit("REFUSED: %s is not in %s" % (PID, SNAP))
draw = json.load(io.open(DRAW, encoding="utf-8"))
pap = list(csv.DictReader(io.open(PAP, encoding="utf-8", errors="replace")))
can = [r for r in pap if r["field"] == "cancer"]
tl = lambda v: float(v) if (v or "").strip() else None
in_draw_csv = sum(1 for r in can if tl(r["from_topup"]) == 0.0 and r["qualifying"] == "1")
topup_n = sum(1 for r in can if tl(r["from_topup"]) == 1.0 and r["qualifying"] == "1")
log = list(csv.DictReader(io.open(LOG, encoding="utf-8", errors="replace")))
four_hundredth = [r for r in log if "400th" in (r.get("note") or "")]
apps = rec.get("applications") or []
abs_ = rec.get("antibodies") or []
prim = [a for a in abs_ if (a.get("role") or "primary") == "primary"]
FIVE = {"WB", "IHC", "IF", "ICC", "FACS"}
techs = sorted({a.get("app") for a in apps if a.get("app")})
ids = rec.get("ids") or {}
in_draw = PID in draw
pos = draw.index(PID) + 1 if in_draw else None
# the deciding sentence: the application's own prep sentence, and an antibody's own evidence
dec = ((apps[0].get("sample") or {}).get("prep_type") or {}).get("source_sentence") if apps else None
ab_raw = next((a.get("dilution_raw") or a.get("raw") or a.get("application_raw")
               for a in prim if (a.get("dilution_raw") or a.get("raw") or a.get("application_raw"))),
              None)
io.open(WORK, "w", encoding="utf-8").write(
    "roots searched:\n  %s\n  %s\n  %s\n  %s\n"
    "in_draw=%s pos=%s techs=%s prim=%d abs=%d domain_status=%r domain_evidence=%r\n"
    "cancer papers.csv: in-draw qualifying %d, top-up qualifying %d\n400th row: %s\n"
    % (SNAP, DRAW, PAP, LOG, in_draw, pos, techs, len(prim), len(abs_),
       ids.get("domain_status"), ids.get("domain_evidence"), in_draw_csv, topup_n, four_hundredth))
print("working values: %s" % WORK)
if not in_draw:
    raise SystemExit("REFUSED: %s is not in the drawn 500; see %s" % (PID, WORK))
if len(four_hundredth) != 1:
    raise SystemExit("REFUSED: the top-up log has %d rows naming the 400th paper, expected 1; see %s"
                     % (len(four_hundredth), WORK))
if in_draw_csv + topup_n != 400:
    raise SystemExit("REFUSED: %d in-draw plus %d top-up qualifying is not 400; see %s"
                     % (in_draw_csv, topup_n, WORK))
qualifies_on_staining = bool(set(techs) & FIVE) and len(prim) > 0
prev_now = 100.0 * in_draw_csv / len(draw)
prev_if = 100.0 * (in_draw_csv + 1) / len(draw)
print("   Q1 in the screened draw of %d, at position %d; not a top-up" % (len(draw), pos))
print("   Q2 techniques %s, primaries %d -> qualifies on staining: %s"
      % (techs, len(prim), qualifies_on_staining))
print("   Q2 domain_status %r, domain_evidence %r" % (ids.get("domain_status"),
                                                      ids.get("domain_evidence")))
print("   Q3 the 400th: %s (%s)" % (four_hundredth[0]["pmcid"], four_hundredth[0]["note"][:60]))
print("   Q4 prevalence %.1f -> %.1f" % (prev_now, prev_if))
NOTE = os.path.join(HERE, "replies", "%s_main_PMC10579373_one_pass_for_Amit.md"
                    % subprocess.check_output(["date", "-u", "-d", "+2 hours",
                                               "+%Y-%m-%d_%H%M"]).decode().strip())
REG.set_deliverable(NOTE)
n = 0
for slug, v, sel, tr in (("draw_position", pos, "1-based position of %s in cancer_drawn_pmcids.json" % PID,
                          "integer"),
                         ("draw_size", len(draw), "entries in cancer_drawn_pmcids.json", "integer"),
                         ("primaries", len(prim), "primary reagent rows on the record", "integer"),
                         ("prevalence_now", prev_now,
                          "cancer qualifying rate in the screened draw as it stands", "round 1"),
                         ("prevalence_if_counted", prev_if,
                          "the same rate with %s counted as qualifying" % PID, "round 1"),
                         ("prevalence_move", prev_if - prev_now,
                          "the difference between the two, in percentage points", "round 1")):
    if "pmc10579373:%s" % slug not in {k for k in REG.__dict__} and True:
        try:
            REG.emit(v, "pmc10579373:%s" % slug, source_file=DRAW if "draw" in slug or
                     "prevalence" in slug else SNAP, selector=sel, transform=tr,
                     source_recipe="cancer_drawn_pmcids.json for the draw and its size, the cancer "
                                   "snapshot for the record, papers.csv for the qualifying counts; "
                                   "the rate is qualifying in draw over the 500 screened.")
            n += 1
        except Exception as e:
            print("   (row %s not emitted: %s)" % (slug, str(e)[:60]))
print("emitted %d rows" % n)
io.open(os.path.expanduser("~/b15/pmc_decided.json"), "w", encoding="utf-8").write(json.dumps(
    {"pos": pos, "draw": len(draw), "techs": techs, "prim": len(prim),
     "qualifies_on_staining": qualifies_on_staining, "fourhundredth": four_hundredth[0],
     "prev_now": prev_now, "prev_if": prev_if, "dec": dec, "ab_raw": ab_raw,
     "domain_status": ids.get("domain_status"), "domain_evidence": ids.get("domain_evidence"),
     "mesh": ids.get("mesh_terms"), "title": ids.get("title"), "journal": ids.get("journal"),
     "note_path": NOTE}, ensure_ascii=False))
print("decision payload written for the note")
