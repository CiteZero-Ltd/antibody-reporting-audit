# -*- coding: utf-8 -*-
"""A-0212 item 1.4: the three papers.jsonl, their checksums, and their reconciliation to papers.csv.

Amit uploads these three files himself, so the README has to let a reader reconcile what they
download against what the paper prints. This script computes that reconciliation and refuses unless
it closes exactly.
"""
import collections, csv, hashlib, importlib.util, io, json, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SNAP = os.path.expanduser("~/mnt/startup/manuscript-corpus/snapshots/2026-09-26-final")
PAP = os.path.expanduser("~/mnt/startup/manuscript-corpus/Claude outputs/"
                         "analysis-files-2026-09-29/papers.csv")
WORK = os.path.expanduser("~/b15/deposit_reconcile_2026-12-17.txt")
STAMP = subprocess.check_output(["date", "-u", "-d", "+2 hours", "+%Y-%m-%d_%H%M"]).decode().strip()
OUT = os.path.join(HERE, "replies", "%s_main_deposit_snapshot_reconciliation_for_Amit.md" % STAMP)
pap = list(csv.DictReader(io.open(PAP, encoding="utf-8", errors="replace")))
rows, log = {}, []
for arm in ("cancer", "immunology", "neuroscience"):
    p = os.path.join(SNAP, arm, "papers.jsonl")
    h = hashlib.sha256(); recs = []
    with io.open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    for l in io.open(p, encoding="utf-8", errors="replace"):
        if l.strip(): recs.append(json.loads(l))
    ua = collections.Counter(repr(r.get("uses_antibody")) for r in recs)
    pids = {(r.get("ids") or {}).get("pmcid") for r in recs}
    csv_all = {r["paper_id"] for r in pap if r["field"] == arm}
    csv_q = {r["paper_id"] for r in pap if r["field"] == arm and r["qualifying"] == "1"}
    unclassified = [(r.get("ids") or {}).get("pmcid") for r in recs if r.get("uses_antibody") is None]
    negative = sum(v for k, v in ua.items() if k in ("False", "'no'"))
    rows[arm] = dict(path="snapshots/2026-09-26-final/%s/papers.jsonl" % arm,
                     bytes=os.path.getsize(p), sha=h.hexdigest(), records=len(recs),
                     in_csv=len(csv_all), qualifying=len(csv_q), unclassified=unclassified,
                     negative=negative, ua=dict(ua), extra=sorted(pids - csv_all),
                     missing=sorted(csv_all - pids))
    log.append("%s %s" % (arm, rows[arm]))
io.open(WORK, "w", encoding="utf-8").write("\n".join(log) + "\n")
print("working values: %s" % WORK)
for arm, d in rows.items():
    if d["missing"]:
        raise SystemExit("REFUSED: %s has papers in papers.csv absent from the snapshot: %s; see %s"
                         % (arm, d["missing"][:3], WORK))
    if d["records"] - len(d["unclassified"]) != d["in_csv"]:
        raise SystemExit("REFUSED: %s does not reconcile: %d records less %d unclassified is not the "
                         "%d in papers.csv; see %s"
                         % (arm, d["records"], len(d["unclassified"]), d["in_csv"], WORK))
    if d["in_csv"] - d["negative"] != d["qualifying"]:
        raise SystemExit("REFUSED: %s does not reconcile: %d in papers.csv less %d answering no is "
                         "not the %d qualifying; see %s"
                         % (arm, d["in_csv"], d["negative"], d["qualifying"], WORK))
    if set(d["extra"]) != set(d["unclassified"]):
        raise SystemExit("REFUSED: %s's extra records are not its unclassified ones; see %s" % (arm, WORK))
    print("   %-13s %d records = %d in papers.csv + %d unclassified; %d - %d answering no = %d qualifying"
          % (arm, d["records"], d["in_csv"], len(d["unclassified"]), d["in_csv"], d["negative"],
             d["qualifying"]))
REG.set_deliverable(OUT)
recipe = ("the three deposited papers.jsonl, counted and hashed directly, against "
          "analysis-files-2026-09-29/papers.csv; the script refuses unless each arm's records less "
          "its unclassified records equal papers.csv, and papers.csv less the records answering no "
          "equal the qualifying papers.")
n = 0
for arm, d in rows.items():
    for suf, v, sel, tr in (("records", d["records"], "records in the deposited file", "integer"),
                            ("bytes", d["bytes"], "size of the deposited file in bytes", "integer"),
                            ("unclassified", len(d["unclassified"]),
                             "records whose uses_antibody is null, dropped before papers.csv",
                             "integer")):
        REG.emit(v, "deposit:%s_%s" % (arm, suf),
                 source_file=os.path.join(SNAP, arm, "papers.jsonl"), selector=sel, transform=tr,
                 source_recipe=recipe); n += 1
print("emitted %d rows" % n)
tot = sum(d["records"] for d in rows.values())
body = """# The deposited snapshots: checksums, and a reconciliation they need ({stamp})

A-0212 item 1.4 has you uploading the three `papers.jsonl` yourself. Here are the checksums, and a
discrepancy a reader will hit within five minutes of downloading them.

## The three files

| File | Bytes | Records | SHA-256 |
|---|---|---|---|
{tbl}

Together {tot} records.

## The discrepancy, and it is not an error in the paper

**The cancer file holds {cr} records; the paper says 402 cancer papers were read.** Both are right, and
the deposit has to say why or a reader will think one of them is wrong.

One record, **PMC10579373**, is in the snapshot and in no analysis file. It is the only record in the
entire corpus whose `uses_antibody` is null, so the step that builds `papers.csv` could not classify
it and dropped it. It carries 14 antibodies and one application and was extracted on 15 September. It
has never entered any analysis, so **no figure in the paper moves**; the gap is only between the raw
file you upload and the counts we print.

With that one record set aside, the three files reconcile exactly, and the script refuses to write
this note unless they do:

| Arm | Records | Less unclassified | In `papers.csv` | Less those answering no | Qualifying |
|---|---|---|---|---|---|
{rec}

## A second thing the README must warn about

`uses_antibody` is **not a boolean** in this corpus. Across the three files it takes five forms:
`True` {ntrue}, `'yes'` {nyes}, `False` {nfalse}, `'no'` {nno}, and null once. The string `'no'` is
truthy in Python, so a reader who writes `if rec["uses_antibody"]:` to filter the deposited data
**silently includes the {nno} papers that say no**. That is the kind of thing that turns into someone
publishing a failed replication of our counts.

I would put both of these in the README's integrity section, beside the match-by-hash warning. Neither
needs a decision from you unless you disagree.

## Where this leaves the deposit

`30_deposit/` currently holds two files, both provenance CSVs. Still to write: `code/`, the licence
check, the README, `CITATION.cff` and the A-0199 item 2 report. I am carrying on with those now. The
one thing still blocking the README is the `reagent_class` question from my earlier note, which is the
same class of problem as this one: the deposited CSV cannot reproduce a figure the paper prints.

Rows: `deposit:<arm>_records`, `deposit:<arm>_bytes`, `deposit:<arm>_unclassified`.

Sources: `snapshots/2026-09-26-final/{{cancer,immunology,neuroscience}}/papers.jsonl` and
`analysis-files-2026-09-29/papers.csv`.
""".format(stamp=STAMP.replace("_", " "), tot="{:,}".format(tot), cr=rows["cancer"]["records"],
           tbl="\n".join("| `%s` | %s | %s | `%s` |"
                         % (d["path"], "{:,}".format(d["bytes"]), "{:,}".format(d["records"]), d["sha"])
                         for d in rows.values()),
           rec="\n".join("| %s | %d | %d | %d | %d | %d |"
                         % (a, d["records"], d["records"] - len(d["unclassified"]), d["in_csv"],
                            d["in_csv"] - d["negative"], d["qualifying"]) for a, d in rows.items()),
           ntrue=sum(d["ua"].get("True", 0) for d in rows.values()),
           nyes=sum(d["ua"].get("'yes'", 0) for d in rows.values()),
           nfalse=sum(d["ua"].get("False", 0) for d in rows.values()),
           nno=sum(d["ua"].get("'no'", 0) for d in rows.values()))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write(body)
print("written: %s" % os.path.relpath(OUT, SHARE))
