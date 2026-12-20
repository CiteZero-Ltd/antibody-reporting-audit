# -*- coding: utf-8 -*-
"""A-0205/A-0206: the Use-of-AI figures, from the run records.

The snapshot figures are parsed out of the A8 census deliverable rather than retyped; the re-read
figures are counted from the two re-read files. Values reach disk before any exit.
"""
import ast, collections, csv, importlib.util, io, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
CEN = os.path.join(HERE, "model_and_prompt_census_output_2026-12-10.txt")
D = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "reread_v2", "full")
LST, CMP = os.path.join(D, "final_reread_list.csv"), os.path.join(D, "v1_v2_per_paper.csv")
OUT = os.path.join(HERE, "results_use_of_ai_2026-12-17.txt")
WORK = os.path.expanduser("~/b15/useofai_values_2026-12-17.txt")

txt = io.open(CEN, encoding="utf-8", errors="replace").read()
block = txt.split("THE 1,200-PAPER SNAPSHOT")[1].split("THE 202 v1 RECORDS")[0]
def grab(label, b=block):
    m = re.search(r"%s\s+(\{.*?\})" % re.escape(label), b, re.S)
    return ast.literal_eval(m.group(1)) if m else None
models = grab("model"); pv = grab("prompt_version"); dates = grab("run date")
mix = re.search(r"version mixture\s+MIXTURE of (\d+)", block)
lst = list(csv.DictReader(io.open(LST, encoding="utf-8", errors="replace")))
cmpr = list(csv.DictReader(io.open(CMP, encoding="utf-8", errors="replace")))
v2 = collections.Counter(r["model_v2"] for r in cmpr)
mismatch = [r["pmcid"] for r in cmpr if r["model_v2"] != r["model_expected"]]
io.open(WORK, "w", encoding="utf-8").write("models %s\npv %s\ndates %s\nmix %s\nv2 %s\nmismatch %s\n"
    % (models, pv, dates, mix.group(1) if mix else None, dict(v2), mismatch))
print("working values: %s" % WORK)
if not models or not pv or not mix:
    raise SystemExit("REFUSED: could not parse the census block; values in %s" % WORK)
if sum(v2.values()) != len(cmpr):
    raise SystemExit("REFUSED: v2 model counts do not sum to the compared papers; values in %s" % WORK)

print("extraction, the 1,200-paper snapshot")
for k, v in models.items():
    print("   %-22s %d" % (k, v))
print("   prompt versions        %s distinct, %s" % (mix.group(1), sorted(pv, key=lambda x: int(x))))
print("   run dates              %s to %s" % (min(d for d in dates if d != "(absent)"),
                                              max(d for d in dates if d != "(absent)")))
print("the re-read's second reading")
for k, v in v2.items():
    print("   %-22s %d" % (k, v))
print("   ran on a model other than the one assigned: %d" % len(mismatch))

REG.set_deliverable(OUT)
recipe = ("the A8 model and prompt census, which reads each record's stored model, prompt version and "
          "run date from the 26 September snapshot, together with the re-read's own list and "
          "comparison files. Records whose model or run date was never stored are counted as absent "
          "rather than assumed.")
n = 0
for k, slug in (("claude-opus-5", "extraction_opus5"), ("claude-opus-5-5", "extraction_opus55"),
                ("(absent)", "extraction_model_not_recorded")):
    REG.emit(models[k], "useofai:%s" % slug, source_file=CEN,
             selector="records in the 1,200-paper snapshot whose stored model is %s" % k,
             transform="integer", source_recipe=recipe); n += 1
REG.emit(int(mix.group(1)), "useofai:extraction_prompt_versions", source_file=CEN,
         selector="distinct prompt versions across the snapshot's records",
         transform="integer", source_recipe=recipe); n += 1
for k, slug in (("claude-opus-5", "reread_opus5"), ("claude-opus-5-5", "reread_opus55")):
    REG.emit(v2[k], "useofai:%s" % slug, source_file=CMP,
             selector="papers whose second reading ran on %s" % k,
             transform="integer", source_recipe=recipe); n += 1
REG.emit(len(mismatch), "useofai:reread_model_mismatches", source_file=CMP,
         selector="compared papers whose second reading ran on a model other than the one assigned",
         transform="integer", source_recipe=recipe); n += 1

doc = ["Use of AI: what ran, on what, and what was not recorded", "",
       "Sources: %s ; %s" % (os.path.relpath(CEN, SHARE), os.path.relpath(CMP, SHARE)), "",
       "extraction, the 1,200-paper snapshot"]
for k, v in models.items():
    doc.append("   %-24s %s" % (k, REG.fmt(v, "integer")))
doc += ["   prompt versions          %s distinct (%s)" % (mix.group(1), ", ".join(sorted(pv, key=lambda x: int(x)))),
        "   run dates                %s to %s" % (min(d for d in dates if d != "(absent)"),
                                                  max(d for d in dates if d != "(absent)")),
        "", "the re-read's second reading"]
for k, v in v2.items():
    doc.append("   %-24s %s" % (k, REG.fmt(v, "integer")))
doc += ["   ran on another model     %s" % REG.fmt(len(mismatch), "integer"), ""]
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(doc))
print("\nwritten: %s" % os.path.relpath(OUT, SHARE))
print("emitted %d rows" % n)
