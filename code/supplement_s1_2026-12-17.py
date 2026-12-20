# -*- coding: utf-8 -*-
"""A-0212 item 2: Table S1, journals with sample sizes, weights, policy flags and STAR/KRT.

Per A-0209 item 2 there is no frame-size column. Per-journal cells are read from the three named
source files; the table's totals are emitted so the figures a reader checks first have rows.
"""
import collections, csv, importlib.util, io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
JRN = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29/journals.csv")
PAP = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29/papers.csv")
STAR = os.path.join(ROOT, "20_starkrt_comparison", "output", "star_flags.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s1_values_2026-12-17.txt")
jr = list(csv.DictReader(io.open(JRN, encoding="utf-8", errors="replace")))
pa = [r for r in csv.DictReader(io.open(PAP, encoding="utf-8", errors="replace")) if r["qualifying"] == "1"]
st = list(csv.DictReader(io.open(STAR, encoding="utf-8", errors="replace")))
POL = [c for c in jr[0] if c.startswith("pol_")]
byj = collections.defaultdict(list)
for r in pa: byj[r["journal"]].append(r)
star_by = collections.defaultdict(lambda: [0, 0])
for r in st:
    if r["star"] == "1": star_by[r["journal"]][0] += 1
    if r["krt"] == "1": star_by[r["journal"]][1] += 1
io.open(WORK, "w", encoding="utf-8").write("journals %d papers %d star rows %d pol %s\n"
    % (len(jr), len(pa), len(st), POL))
print("working values: %s" % WORK)
if len(jr) != 60 or len(pa) != 1200:
    raise SystemExit("REFUSED: %d journals and %d qualifying papers, expected 60 and 1,200; values in %s"
                     % (len(jr), len(pa), WORK))
REG.set_deliverable(SUP)
recipe = ("journals.csv for the journal list and its policy coding, papers.csv for each paper's field, "
          "sampling cell and weight, and star_flags.csv for the Key Resources Table and STAR Methods "
          "markers. Per-journal cells are read from those files; these rows are the table's totals.")
R0 = {r["location"].split(":", 1)[1] for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript",
     "numbers_register_2026-12-12.csv"), encoding="utf-8")) if ":" in r["location"]}
n = 0
for slug, val, sel in (("journals", len(jr), "journals in the corpus"),
                       ("qualifying_papers", len(pa), "qualifying papers across the 60 journals"),
                       ("policy_items_coded", len(POL), "journal-policy items coded per journal"),
                       ("papers_with_star", sum(v[0] for v in star_by.values()),
                        "papers whose record carries a STAR Methods section"),
                       ("papers_with_krt", sum(v[1] for v in star_by.values()),
                        "papers whose record carries a Key Resources Table")):
    if "s1:%s" % slug not in R0:
        REG.emit(val, "s1:%s" % slug, source_file=JRN if slug in ("journals", "policy_items_coded") else
                 (PAP if slug == "qualifying_papers" else STAR), selector=sel, transform="integer",
                 source_recipe=recipe); n += 1
print("emitted %d total rows" % n)
R = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
     io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"), encoding="utf-8"))
     if ":" in r["location"]}
lines = ["", "### Table S1. Journals, sample sizes, weights, policy coding and STAR or KRT", "",
         "All %s journals, with the %s qualifying papers they contributed. There is no frame-size "
         "column: per-journal frame sizes exist only for neuroscience, so frame sizes are given by "
         "stratum in S-M1 instead (A-0209 item 2)."
         % (R.get("s1:journals", "-"), R.get("s1:qualifying_papers", "-")), "",
         "| Journal | Field(s) | Sampling cells | Papers | Weight, low to high | Policy items required | STAR | KRT |",
         "|---|---|---|---|---|---|---|---|"]
for j in sorted(jr, key=lambda x: (-len(byj.get(x["journal"], [])), x["journal"])):
    nm = j["journal"]
    ps = byj.get(nm, [])
    cells = sorted({p["sampling_cell"] for p in ps})
    ws = sorted(float(p["weight"]) for p in ps) if ps else []
    req = sum(1 for c in POL if (j[c] or "").strip() == "required")
    s, k = star_by.get(nm, [0, 0])
    lines.append("| %s | %s | %s | %d | %s | %d of %s | %d | %d |"
                 % (nm, j["fields"], len(cells), len(ps),
                    ("%.1f to %.1f" % (ws[0], ws[-1])) if ws else "-", req,
                    R.get("s1:policy_items_coded", "-"), s, k))
lines += ["", "Rows: `s1:journals`, `s1:qualifying_papers`, `s1:policy_items_coded`, "
          "`s1:papers_with_star`, `s1:papers_with_krt`. Per-journal cells are read from the source "
          "files named below rather than carrying a row each; see the note on the register's scope.", "",
          "Sources: `analysis-files-2026-09-29/journals.csv` for the journal list and policy coding; "
          "`analysis-files-2026-09-29/papers.csv` for fields, sampling cells and weights; "
          "`20_starkrt_comparison/output/star_flags.csv` for the STAR and KRT markers.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S1 appended: %d journal rows; supplement now %d bytes" % (len(jr), os.path.getsize(SUP)))
print("   totals: %s journals, %s papers, star %s, krt %s"
      % (R.get("s1:journals"), R.get("s1:qualifying_papers"), R.get("s1:papers_with_star"),
         R.get("s1:papers_with_krt")))
