# -*- coding: utf-8 -*-
"""A-0216 item 4: a per-paper licence file, from licence statements already on the share.

The licence is read from each paper's own bundle text, which is where the article states it. No
network fetch. Papers with no bundle, or whose bundle states none, are recorded as 'not recorded'.
"""
import collections, csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
MC = os.path.expanduser("~/mnt/startup/manuscript-corpus")
PAP = os.path.join(MC, "Claude outputs", "analysis-files-2026-09-29", "papers.csv")
OUT = os.path.join(SHARE, "30_deposit", "data", "paper_licences_2026-12-18.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/paper_licences_2026-12-18.txt")
bundles = {}
for d, _, fs in os.walk(MC):
    if not d.endswith("/bundles"): continue
    for f in fs:
        m = re.match(r"^(PMC\d+)\.txt$", f)
        if m: bundles.setdefault(m.group(1), os.path.join(d, f))
PAT = re.compile(r"creativecommons\.org/licenses/([a-z\-]+)/(\d\.\d)", re.I)
PD = re.compile(r"creativecommons\.org/publicdomain/(zero)/(\d\.\d)", re.I)
pap = list(csv.DictReader(io.open(PAP, encoding="utf-8", errors="replace")))
rows, counts = [], collections.Counter()
for r in pap:
    pid = r["paper_id"]
    p = bundles.get(pid)
    lic, how = "not recorded", "no bundle on the share"
    if p:
        try:
            t = io.open(p, encoding="utf-8", errors="replace").read()
            m = PAT.search(t)
            if m:
                lic = "CC %s %s" % (m.group(1).upper(), m.group(2)); how = "stated in the article"
            else:
                m = PD.search(t)
                if m:
                    lic = "CC0 %s" % m.group(2); how = "stated in the article"
                else:
                    how = "bundle read, no licence statement found"
        except Exception as e:
            how = "bundle unreadable: %s" % str(e)[:40]
    counts[lic] += 1
    rows.append({"paper_id": pid, "field": r["field"], "journal": r["journal"],
                 "qualifying": r["qualifying"], "access_route": r.get("access_route", ""),
                 "licence": lic, "licence_source": how})
io.open(WORK, "w", encoding="utf-8").write("papers %d | bundles %d | counts %s\n"
                                           % (len(rows), len(bundles), dict(counts)))
print("working values: %s" % WORK)
if len(rows) != len(pap):
    raise SystemExit("REFUSED: %d rows for %d papers; see %s" % (len(rows), len(pap), WORK))
if sum(counts.values()) != len(rows):
    raise SystemExit("REFUSED: the licence counts do not sum to the rows; see %s" % WORK)
print("   %d papers | %d have a bundle" % (len(rows), sum(1 for r in rows if r["licence_source"] != "no bundle on the share")))
for k, v in counts.most_common():
    print("      %-18s %4d" % (k, v))
buf = io.StringIO()
w = csv.DictWriter(buf, fieldnames=["paper_id", "field", "journal", "qualifying", "access_route",
                                    "licence", "licence_source"], lineterminator="\n")
w.writeheader()
for r in rows: w.writerow(r)
with GUARD.open_for_write(OUT, "w", encoding="utf-8-sig") as f:
    f.write(buf.getvalue())
print("written: 30_deposit/data/paper_licences_2026-12-18.csv")
REG.set_deliverable(SUP)
have = {r["location"].split(":", 1)[1] for r in csv.DictReader(
        io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                encoding="utf-8")) if ":" in r["location"]}
rec = ("each paper's own bundle text on the corpus mount, searched for a Creative Commons licence "
       "URL; no network fetch. Papers with no bundle, or whose bundle states no licence, are "
       "recorded as not recorded.")
emit = [("papers_total", len(rows), "papers in the licence file"),
        ("not_recorded", counts.get("not recorded", 0), "papers with no licence recorded")]
for k, v in counts.most_common():
    if k == "not recorded": continue
    emit.append(("lic_" + re.sub(r"[^a-z0-9]+", "_", k.lower()).strip("_"), v,
                 "papers whose article states %s" % k))
for slug, v, sel in emit:
    if "paperlic:%s" % slug not in have:
        REG.emit(v, "paperlic:%s" % slug, source_file=PAP, selector=sel, transform="integer",
                 source_recipe=rec)
print("emitted %d rows" % len(emit))
