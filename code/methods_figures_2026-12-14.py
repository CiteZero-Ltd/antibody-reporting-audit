# -*- coding: utf-8 -*-
"""A-0177 step 3: the Methods figures that describe our own procedure, wired to the register.

Every value is computed from its source here and asserted against the number the v0.4 Methods
prints. If any disagrees the script refuses and writes nothing. Numbers blocked on a [TO FILL] and
numbers that are dates, labels or file-name fragments are not emitted; they are listed in the reply.
"""
import collections, csv, importlib.util, io, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
CO = os.path.expanduser("~/mnt/startup/manuscript-corpus")
VALID = os.path.join(ROOT, "11_manual_check", "validation")
PACK = os.path.join(VALID, "stats_pack_2026-12-07b")
SCOR = os.path.join(VALID, "scoring")
OUT = os.path.join(HERE, "methods_sentence_design_and_validation_2026-12-14.txt")

def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m

REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

KITP = os.path.join(PACK, "papers.csv")
SEPTP = os.path.join(CO, "Claude outputs", "analysis-files-2026-09-29", "papers.csv")
STRUCT = os.path.join(SCOR, "_blind30_structure.json")
BMETA = os.path.join(SCOR, "_bootstrap_meta.json")
B1ITEMS = os.path.join(PACK, "batch1_audit_items.csv")
B1PAPERS = os.path.join(VALID, "batch1_papers_effective_36.txt")
RRLIST = os.path.join(CO, "reread_v2", "full", "final_reread_list.csv")
JAUDIT = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "results-2026-09-26",
                      "journal_audit.json")

kit = list(csv.DictReader(io.open(KITP, encoding="utf-8", errors="replace")))
sept = list(csv.DictReader(io.open(SEPTP, encoding="utf-8", errors="replace")))
struct = json.load(io.open(STRUCT, encoding="utf-8"))
bmeta = json.load(io.open(BMETA, encoding="utf-8"))
b1 = list(csv.DictReader(io.open(B1ITEMS, encoding="utf-8", errors="replace")))
b1p = [l.strip() for l in io.open(B1PAPERS, encoding="utf-8") if l.strip()]
rr = list(csv.DictReader(io.open(RRLIST, encoding="utf-8", errors="replace")))
jaud = json.load(io.open(JAUDIT, encoding="utf-8"))["audit"]

strata_by_field = collections.defaultdict(set)
journals_by_field = collections.defaultdict(set)
for r in kit:
    strata_by_field[r["field"]].add(r["stratum"])
    journals_by_field[r["field"]].add(r["journal"])
at = [r for r in b1 if r["item_type"] == "antibody_table"]
altered = [r for r in at if (r["planted_shown_value"] or "").strip()]
blanked = [r for r in at if not (r["planted_shown_value"] or "").strip()]
steps = [r for r in b1 if r["item_type"] == "protocol_step"]

JOBS = [
    ("design:n_strata", len({r["stratum"] for r in kit}), 28, KITP, "distinct stratum values over the 1,200"),
    ("design:strata_cancer", len(strata_by_field["cancer"]), 6, KITP, "distinct stratum values, field == cancer"),
    ("design:strata_immunology", len(strata_by_field["immunology"]), 10, KITP, "distinct stratum values, field == immunology"),
    ("design:strata_neuroscience", len(strata_by_field["neuroscience"]), 12, KITP, "distinct stratum values, field == neuroscience"),
    ("design:journals_contributing", len({r["journal"] for r in kit}), 60, KITP, "distinct journal values over the 1,200"),
    ("design:journals_cancer", len(journals_by_field["cancer"]), 18, KITP, "distinct journal values, field == cancer"),
    ("design:journals_immunology", len(journals_by_field["immunology"]), 23, KITP, "distinct journal values, field == immunology"),
    ("design:journals_neuroscience", len(journals_by_field["neuroscience"]), 29, KITP, "distinct journal values, field == neuroscience"),
    ("design:papers_drawn", len(sept), 1358, SEPTP, "all rows"),
    ("design:papers_qualifying", sum(1 for r in sept if r["qualifying"] == "1"), 1200, SEPTP, "qualifying == 1"),
    ("design:papers_not_qualifying", sum(1 for r in sept if r["qualifying"] != "1"), 158, SEPTP, "qualifying != 1"),
    ("design:papers_per_field", min(collections.Counter(r["field"] for r in kit).values()), 400, KITP, "papers per field"),
    ("estimation:bootstrap_replicates", bmeta["reps"], 2000, BMETA, "reps"),
    ("estimation:bootstrap_seed", bmeta["seed"], 20261204, BMETA, "seed"),
    ("estimation:bootstrap_strata", bmeta["strata"], 28, BMETA, "strata"),
    ("journals:with_instructions_coded", jaud["journals_coded_with_papers"], 47, JAUDIT, "audit.journals_coded_with_papers"),
    ("validation:blind_papers", struct["papers"], 30, STRUCT, "papers"),
    ("validation:blind_pairs", struct["pairs"], 207, STRUCT, "pairs"),
    ("validation:blind_items_adjudicated", struct["items"], 103, STRUCT, "items"),
    ("validation:batch1_papers", len(b1p), 36, B1PAPERS, "one paper id per line"),
    ("validation:batch1_values_altered", len(altered), 26, B1ITEMS, "item_type == antibody_table and planted_shown_value non-blank"),
    ("validation:batch1_values_blanked", len(blanked), 22, B1ITEMS, "item_type == antibody_table and planted_shown_value blank"),
    ("validation:batch1_protocol_items", len(steps), 12, B1ITEMS, "item_type == protocol_step"),
    ("validation:reread_papers", len(rr), 202, RRLIST, "all rows"),
]
bad = [(loc, got, want) for loc, got, want, _s, _sel in JOBS if got != want]
if bad:
    print("REFUSED: computed values disagree with the v0.4 Methods. Nothing written or registered.")
    for loc, got, want in bad:
        print("    %-44s computed %s, Methods prints %s" % (loc, got, want))
    sys.exit(1)
print("verification: all %d Methods figures reproduce what v0.4 prints" % len(JOBS))

L = ["Methods figures: design, estimation and validation counts",
     "",
     "Every number below is computed by 00_CONTROL/methods_figures_2026-12-14.py from the source",
     "named in its register row, and each was checked against the figure the v0.4 Methods prints",
     "before this file was written.",
     ""]
for loc, got, _w, _s, sel in JOBS:
    L.append("%-44s %s" % (loc, got))
L.append("")
body = "\n".join(L)
if u"—" in body:
    sys.exit("REFUSED: em dash")

REG.set_deliverable(OUT)
for loc, got, _w, src, sel in JOBS:
    REG.emit(got, loc, source_file=src, selector=sel, transform="integer")
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write(body)
print("written: %s (%d bytes)" % (os.path.basename(OUT), os.path.getsize(OUT)))
print("registered %d rows" % len(JOBS))
