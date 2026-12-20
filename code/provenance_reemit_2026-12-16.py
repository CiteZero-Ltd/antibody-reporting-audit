# -*- coding: utf-8 -*-
"""A-0200 item 1 steps 2 and 3: re-emit the provenance rows against sources that can produce them.

The defect: every row named papers.csv, which carries no input hash and so cannot produce a
classification of input hashes. papers.csv supplies only the restriction to the 1,200.
Two evidence files are written and hashed, and the rows cite the classification file.
Withdrawn rows are preserved with a pointer to their successor, not deleted.
"""
import collections, csv, hashlib, importlib.util, io, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
ROOT = os.path.dirname(HERE); VAL = os.path.join(ROOT, "11_manual_check", "validation")
REGISTER = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
C = os.path.expanduser("~/mnt/startup/manuscript-corpus")
PAPERS = os.path.join(VAL, "stats_pack_2026-12-07b", "papers.csv")
JSONL = {f: os.path.join(C, "snapshots", "2026-09-26-final", f, "papers.jsonl")
         for f in ("cancer", "immunology", "neuroscience")}

papers = {r["paper_id"]: r["field"] for r in csv.DictReader(io.open(PAPERS, encoding="utf-8"))}
rec = {}
for fld, jp in JSONL.items():
    for l in io.open(jp, encoding="utf-8", errors="replace"):
        d = json.loads(l); pid = (d.get("ids") or {}).get("pmcid")
        if pid in papers: rec[pid] = ((d.get("source") or {}).get("methods_sha256") or "").strip()
found = json.load(io.open(os.path.expanduser("~/b15/match.json"), encoding="utf-8"))["found"]
idx = json.load(io.open(os.path.expanduser("~/b15/index_rows.json"), encoding="utf-8"))["rows"]

# 1. the file index, every candidate hashed
IDXP = os.path.join(VAL, "provenance_file_index_2026-12-16.csv")
if not os.path.exists(IDXP):
    with GUARD.open_for_write(IDXP, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["path", "sha256", "paper_id_in_name"])
        for p in sorted(idx):
            w.writerow([p, idx[p][0], idx[p][1]])
print("file index: %d rows, sha256 %s" % (len(idx), sha(IDXP)[:16]))

# 2. the per-paper classification, which is what the counts are counts of
CLSP = os.path.join(VAL, "provenance_classification_2026-12-16.csv")
cls = {}
for pid, h in rec.items():
    cls[pid] = ("no_hash" if not h else "digest16" if len(h) == 16
                else ("located" if pid in found else "not_found"))
if not os.path.exists(CLSP):
    with GUARD.open_for_write(CLSP, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["paper_id", "field", "recorded_methods_sha256", "class",
                    "located_path", "located_sha256"])
        for pid in sorted(rec):
            lp = found.get(pid, "")
            w.writerow([pid, papers[pid], rec[pid], cls[pid], lp,
                        idx.get(lp, ["", ""])[0] if lp else ""])
print("classification: %d rows, sha256 %s" % (len(cls), sha(CLSP)[:16]))

# internal consistency only
t = collections.defaultdict(collections.Counter)
for pid, c in cls.items(): t[c][papers[pid]] += 1
tot = {c: sum(v.values()) for c, v in t.items()}
if sum(tot.values()) != 1200: sys.exit("REFUSED: classes sum to %d" % sum(tot.values()))
for pid, p in found.items():
    if idx.get(p, ["", ""])[0] != rec[pid]:
        sys.exit("REFUSED: %s located at a file whose hash is not its recorded hash" % pid)

# 3. withdraw the rows citing papers.csv, preserving them with a pointer
rows = REG.rows(REGISTER)
doomed = [r for r in rows if r["location"].startswith("results_input_provenance_2026-12-16.txt:")]
keep = [r for r in rows if not r["location"].startswith("results_input_provenance_2026-12-16.txt:")]
if len(doomed) != 11: sys.exit("REFUSED: %d rows to withdraw, expected 11" % len(doomed))
WD = os.path.join(ROOT, "12_manuscript", "register_withdrawn_2026-12-16.csv")
prior = list(csv.DictReader(io.open(WD, encoding="utf-8-sig"))) if os.path.exists(WD) else []
OUTD = "results_input_provenance_2026-12-16b.txt"
with GUARD.open_for_write(WD, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=REG.COLS + ["withdrawn_because", "superseded_by"],
                       lineterminator="\n"); w.writeheader()
    for r in prior: w.writerow(r)
    for r in doomed:
        d = dict(r)
        d["withdrawn_because"] = ("source_file named papers.csv, which holds no input hash and "
                                  "cannot produce a classification of input hashes (A-0200 item 1b)")
        d["superseded_by"] = OUTD + ":" + r["location"].split(":", 1)[1]
        w.writerow(d)
with GUARD.open_for_write(REGISTER, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=REG.COLS); w.writeheader()
    for r in keep: w.writerow(r)
print("withdrew %d rows into %s; %d remain" % (len(doomed), os.path.basename(WD), len(keep)))

# 4. re-emit against the classification file
OUT = os.path.join(HERE, OUTD)
if os.path.exists(OUT): sys.exit("REFUSED: the deliverable exists")
RECIPE = ("counted over provenance_classification_2026-12-16.csv, one row per paper. That file is "
          "built from the recorded input hashes in snapshots/2026-09-26-final/{cancer,immunology,"
          "neuroscience}/papers.jsonl (sha256 %s, %s, %s), matched against "
          "provenance_file_index_2026-12-16.csv (sha256 %s), which hashes every file under both "
          "roots whose name carries a paper's PMC id, with no directory-name filter. papers.csv "
          "(sha256 %s) supplies only the restriction to the 1,200."
          % (sha(JSONL["cancer"])[:16], sha(JSONL["immunology"])[:16],
             sha(JSONL["neuroscience"])[:16], sha(IDXP)[:16], sha(PAPERS)[:16]))
FIELDS = ("cancer", "immunology", "neuroscience")
n = 0
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    REG.set_deliverable(OUT)
    f.write("Input provenance of the 1,200 readings (A-0200 item 1)\n\n")
    for c in ("located", "not_found", "digest16", "no_hash"):
        REG.emit(tot[c], "provenance:%s" % c, source_file=CLSP,
                 selector="rows with class == %s" % c, transform="integer",
                 source_recipe=RECIPE); n += 1
        f.write("%-12s %5d\n" % (c, tot[c]))
        if c in ("located", "not_found"):
            for fl in FIELDS:
                REG.emit(t[c][fl], "provenance:%s_%s" % (c, fl), source_file=CLSP,
                         selector="rows with class == %s and field == %s" % (c, fl),
                         transform="integer", source_recipe=RECIPE); n += 1
                f.write("  %-9s %-14s %4d\n" % (c, fl, t[c][fl]))
    pct = 100.0 * tot["located"] / 1200
    REG.emit(pct, "provenance:located_pct", source_file=CLSP,
             selector="rows with class == located, as a percentage of all 1,200 rows",
             transform="round 1", source_recipe=RECIPE); n += 1
    f.write("%-12s %5.1f%%\n" % ("located %", pct))
print("re-emitted %d rows against %s" % (n, os.path.basename(CLSP)))
print("located %d (%.1f%%), not found %d, digest16 %d, no hash %d"
      % (tot["located"], pct, tot["not_found"], tot["digest16"], tot["no_hash"]))
