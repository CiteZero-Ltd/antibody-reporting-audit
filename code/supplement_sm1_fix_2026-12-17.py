# -*- coding: utf-8 -*-
"""A-0210 item 5: the two S-M1 fixes, with the counts emitted rather than typed.

Both export totals are summed from the manifests' own stratum headers. The top-up clause cites the
register row already emitted for cancer's top-up papers. Values reach disk before any exit.
"""
import csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
AUD = os.path.join(ROOT, "10_antibody_reporting_audit")
M1 = os.path.join(AUD, "input", "manifest_cancer.csv")
M2 = os.path.join(AUD, "input", "searches", "manifest.csv")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/sm1_fix_values_2026-12-17.txt")
def header(p):
    lines = [l for l in io.open(p, encoding="utf-8", errors="replace") if l.startswith("#")]
    exported = sum(int(m.group(1)) for l in lines
                   for m in [re.search(r"exported,(\d+)", l)] if m)
    ck = re.search(r"checksum,([0-9a-f]+)", lines[0])
    sd = re.search(r"seed,(\d+)", lines[0])
    return exported, (ck.group(1) if ck else None), (sd.group(1) if sd else None)
e1, c1, s1 = header(M1)
e2, c2, s2 = header(M2)
R = {r["location"].split(":", 1)[1]: r["number_as_printed"]
     for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                                     encoding="utf-8")) if ":" in r["location"]}
io.open(WORK, "w", encoding="utf-8").write("m1 %s %s %s\nm2 %s %s %s\ntopup %s\n"
    % (e1, c1, s1, e2, c2, s2, R.get("screening:qualifying_from_topup_cancer")))
print("working values: %s" % WORK)
if s1 != s2:
    raise SystemExit("REFUSED: the two manifests do not share a seed; values in %s" % WORK)
if "screening:qualifying_from_topup_cancer" not in R:
    raise SystemExit("REFUSED: the cancer top-up row is not in the register; values in %s" % WORK)
print("   manifest_cancer.csv  exported %d  checksum %s" % (e1, c1))
print("   searches/manifest.csv exported %d  checksum %s" % (e2, c2))

REG.set_deliverable(SUP)
recipe = ("summed from each manifest's own stratum header lines. RE-READ established that "
          "input/manifest_cancer.csv is the operative draw behind the printed cancer frame and that "
          "input/searches/manifest.csv is a separate export under the same seed which contributed no "
          "paper of its own to the corpus.")
n = 0
for slug, val, sel in (("cancer_frame_operative", e1,
                        "sum of the exported counts in manifest_cancer.csv, the operative cancer frame"),
                       ("cancer_frame_other_export", e2,
                        "sum of the exported counts in searches/manifest.csv, the separate export")):
    if "s_m1:%s" % slug not in R:
        REG.emit(val, "s_m1:%s" % slug, source_file=M1 if slug.endswith("operative") else M2,
                 selector=sel, transform="integer", source_recipe=recipe); n += 1
print("emitted %d rows" % n)
R2 = {r["location"].split(":", 1)[1]: r["number_as_printed"]
      for r in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                                      encoding="utf-8")) if ":" in r["location"]}
cur = io.open(SUP, encoding="utf-8").read()
OLD = ("A second manifest of the same draw, "
       "`input/searches/manifest.csv`, records the same seed with checksum `%s`; the two "
       "differ and the discrepancy is unresolved." % c2)
NEW = ("The operative draw is `input/manifest_cancer.csv`, checksum `%s`, whose stratum exports sum to "
       "%s, the printed cancer frame. `input/searches/manifest.csv`, checksum `%s`, is a separate "
       "export under the same seed, summing to %s; it contributed no paper of its own to the corpus. "
       "A further %s cancer papers entered as top-ups from the same exported frame, as for immunology."
       % (c1, R2.get("s_m1:cancer_frame_operative"), c2, R2.get("s_m1:cancer_frame_other_export"),
          R2.get("screening:qualifying_from_topup_cancer")))
if OLD not in cur:
    raise SystemExit("REFUSED: the unresolved-discrepancy sentence is not where expected; the "
                     "supplement is untouched; values in %s" % WORK)
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.replace(OLD, NEW))
after = io.open(SUP, encoding="utf-8").read()
print("S-M1 fixed: discrepancy sentence gone = %s | operative-draw clause present = %s | top-ups = %s"
      % (OLD not in after, "operative draw is" in after,
         ("further %s cancer papers" % R2.get("screening:qualifying_from_topup_cancer")) in after))
print("supplement now %d bytes" % os.path.getsize(SUP))
