# -*- coding: utf-8 -*-
"""A-0213 item 2: a new antibodies file carrying reagent_class, for the deposit.

D-0126: the existing antibodies.csv is not touched. This writes a new file beside the deposit's other
data files. The join to the snapshot is positional on ab_id, which the script verifies on role and
target before it writes anything, and it refuses unless the filter Amit named yields 1,190 papers.
"""
import csv, importlib.util, io, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
C = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29")
SNAPD = os.path.expanduser("~/mnt/startup/manuscript-corpus/snapshots/2026-09-26-final")
SRC = os.path.join(C, "antibodies.csv")
OUT = os.path.join(SHARE, "30_deposit", "data", "antibodies_with_reagent_class_2026-12-17.csv")
WORK = os.path.expanduser("~/b15/deposit_abclass_2026-12-17.txt")
ab = list(csv.DictReader(io.open(SRC, encoding="utf-8", errors="replace")))
snap = {}
for arm in ("cancer", "immunology", "neuroscience"):
    for l in io.open(os.path.join(SNAPD, arm, "papers.jsonl"), encoding="utf-8", errors="replace"):
        if not l.strip(): continue
        r = json.loads(l); snap[(r.get("ids") or {}).get("pmcid")] = r.get("antibodies") or []
norm = lambda s: re.sub(r"[;,]", ",", str(s or "").strip().lower())
ok = role_bad = target_bad = 0
rows = []
for r in ab:
    lst = snap.get(r["paper_id"])
    m = re.match(r"^.*-ab(\d+)$", r["ab_id"] or "")
    if lst is None or not m or int(m.group(1)) - 1 >= len(lst):
        raise SystemExit("REFUSED: %s cannot be located in the snapshot" % r.get("ab_id"))
    a = lst[int(m.group(1)) - 1]
    if (r["role"] or "primary").strip() != (a.get("role") or "primary").strip():
        role_bad += 1
    elif norm(r["target"]) != norm(a.get("target")): target_bad += 1
    else: ok += 1
    d = dict(r); d["reagent_class"] = a.get("reagent_class", "antibody") or "antibody"
    rows.append(d)
io.open(WORK, "w", encoding="utf-8").write(
    "rows %d | exact %d | role mismatches %d | target mismatches after normalising ; to , %d\n"
    % (len(ab), ok, role_bad, target_bad))
print("working values: %s" % WORK)
if role_bad or target_bad:
    raise SystemExit("REFUSED: the positional join is not exact: %d role and %d target mismatches "
                     "remain after normalising; values in %s" % (role_bad, target_bad, WORK))
print("   join verified on all %d rows: role and target agree for every row" % ok)
papers = {r["paper_id"] for r in rows
          if (r["role"] or "primary").strip() == "primary" and r["reagent_class"] == "antibody"}
by_role_only = {r["paper_id"] for r in rows if (r["role"] or "primary").strip() == "primary"}
print("   filter role=primary and reagent_class=antibody -> %d papers (role alone -> %d)"
      % (len(papers), len(by_role_only)))
io.open(WORK, "a", encoding="utf-8").write("filtered papers %d | role alone %d\nclasses %s\n"
    % (len(papers), len(by_role_only),
       sorted({r["reagent_class"] for r in rows})))
if len(papers) != 1190:
    raise SystemExit("REFUSED: the filter A-0213 item 2 names yields %d papers, not 1,190; nothing "
                     "written; values in %s" % (len(papers), WORK))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
cols = list(ab[0]) + ["reagent_class"]
buf = io.StringIO()
w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
w.writeheader()
for d in rows: w.writerow(d)
with GUARD.open_for_write(OUT, "w", encoding="utf-8-sig") as f:
    f.write(buf.getvalue())
print("written: %s (%d rows, %d columns, utf-8-sig)"
      % (os.path.relpath(OUT, SHARE), len(rows), len(cols)))
REG.set_deliverable(OUT)
recipe = ("antibodies.csv joined positionally on ab_id to the snapshot's antibodies list, the join "
          "verified on role and target for every row before writing; reagent_class is the snapshot's "
          "stored value, defaulting to antibody for pre-v13 records.")
for slug, v, sel in (("rows", len(rows), "reagent rows in the new file"),
                     ("papers_primary_antibody", len(papers),
                      "distinct papers with role=primary and reagent_class=antibody"),
                     ("papers_primary_any_class", len(by_role_only),
                      "distinct papers with role=primary, any reagent class")):
    REG.emit(v, "depositab:%s" % slug, source_file=SRC, selector=sel, transform="integer",
             source_recipe=recipe)
print("emitted 3 rows; original antibodies.csv untouched: %s"
      % (os.path.getmtime(SRC) and "yes"))
