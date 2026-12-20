# -*- coding: utf-8 -*-
"""A-0226 item 2: assemble the XML-derived licence table, list the changes, re-emit the rows."""
import collections, csv, importlib.util, io, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
MC = os.path.expanduser("~/mnt/startup/manuscript-corpus")
PAP = os.path.join(MC, "Claude outputs", "analysis-files-2026-09-29", "papers.csv")
DATA = os.path.join(SHARE, "30_deposit", "data")
OLD = os.path.join(DATA, "paper_licences_2026-12-18.csv")
OUT = os.path.join(DATA, "paper_licences_2026-12-18b.csv")
CHG = os.path.join(DATA, "paper_licences_changed_2026-12-18b.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
REGCSV = os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv")
WDR = os.path.join(ROOT, "12_manuscript", "register_withdrawn_2026-12-16.csv")
cache = json.load(io.open(os.path.expanduser("~/b15/lic_cache.json"), encoding="utf-8"))
pap = list(csv.DictReader(io.open(PAP, encoding="utf-8", errors="replace")))
old = {r["paper_id"]: r for r in csv.DictReader(io.open(OLD, encoding="utf-8-sig"))}
rows, counts, changed, srcs = [], collections.Counter(), [], collections.Counter()
for r in pap:
    pid = r["paper_id"]
    lic, how, ev, hx = cache[pid]
    counts[lic] += 1; srcs[how.split("(")[0].strip()] += 1
    rows.append({"paper_id": pid, "field": r["field"], "journal": r["journal"],
                 "qualifying": r["qualifying"], "licence": lic, "licence_source": how,
                 "evidence": ev, "has_xml": hx})
    o = (old.get(pid) or {}).get("licence", "")
    if o and o != lic:
        changed.append({"paper_id": pid, "old_licence": o, "new_licence": lic,
                        "new_source": how, "xml_evidence": ev})
noxml = sum(1 for r in rows if not r["has_xml"])
print("   papers %d | with XML %d | without XML %d" % (len(rows), len(rows) - noxml, noxml))
print("   CHANGED: %d" % len(changed))
for k, v in counts.most_common(): print("      %-18s %4d" % (k, v))
print("   by evidence route:")
for k, v in srcs.most_common(): print("      %-44s %4d" % (k, v))
if len(rows) != len(pap):
    raise SystemExit("REFUSED: row count mismatch")
for path, data, cols in (
        (OUT, rows, ["paper_id", "field", "journal", "qualifying", "licence", "licence_source",
                     "evidence", "has_xml"]),
        (CHG, changed, ["paper_id", "old_licence", "new_licence", "new_source", "xml_evidence"])):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for d in data: w.writerow(d)
    with GUARD.open_for_write(path, "w", encoding="utf-8-sig") as f:
        f.write(buf.getvalue())
t = [c for c in changed if c["paper_id"] == "PMC12663930"]
print("   PMC12663930: %s" % (("%s -> %s via %s" % (t[0]["old_licence"], t[0]["new_licence"],
                                                    t[0]["new_source"])) if t else "UNCHANGED"))
# ---- withdraw the old paperlic rows, emit the new ----
regrows = list(csv.DictReader(io.open(REGCSV, encoding="utf-8")))
keep = [r for r in regrows if not r["location"].split(":", 1)[-1].startswith("paperlic:")]
gone = [r for r in regrows if r["location"].split(":", 1)[-1].startswith("paperlic:")]
wd = list(csv.DictReader(io.open(WDR, encoding="utf-8-sig")))
wcols = list(wd[0]) if wd else list(regrows[0]) + ["withdrawn_because", "superseded_by"]
for r in gone:
    d = dict(r)
    d["withdrawn_because"] = ("superseded: the licences were read from the article prose, which took "
                              "the first Creative Commons URL in the text and could pick up one that "
                              "was not the article's own. Re-read from the JATS permissions block.")
    d["superseded_by"] = "supplement_v1_2026-12-17.md:paperlicx:*"
    wd.append(d)
for path, data, cols in ((WDR, wd, wcols), (REGCSV, keep, list(regrows[0]))):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for d in data: w.writerow({k: d.get(k, "") for k in cols})
    enc = "utf-8-sig" if path == WDR else "utf-8"
    with GUARD.open_for_write(path, "w", encoding=enc) as f:
        f.write(buf.getvalue())
print("   withdrew %d paperlic rows; register now %d" % (len(gone), len(keep)))
REG.set_deliverable(SUP)
rec = ("each paper's JATS XML permissions block: the ali:license_ref URL, then license/@xlink:href, "
       "then the licence content-type, mapped by canonical URL; the bundle prose only where no XML "
       "exists or the permissions block states no licence.")
have = {r["location"].split(":", 1)[1] for r in keep if ":" in r["location"]}
emit = [("papers_total", len(rows), "papers in the licence table"),
        ("with_xml", len(rows) - noxml, "papers whose article XML was read"),
        ("without_xml", noxml, "papers with no article XML on the share"),
        ("changed_from_prose", len(changed), "papers whose licence the XML corrected"),
        ("not_recorded", counts.get("not recorded", 0), "papers with no licence recorded")]
for k, v in counts.most_common():
    if k == "not recorded": continue
    emit.append(("lic_" + re.sub(r"[^a-z0-9]+", "_", k.lower()).strip("_"), v,
                 "papers whose article declares %s" % k))
for slug, v, sel in emit:
    if "paperlicx:%s" % slug not in have:
        REG.emit(v, "paperlicx:%s" % slug, source_file=PAP, selector=sel, transform="integer",
                 source_recipe=rec)
print("   emitted %d paperlicx rows" % len(emit))
