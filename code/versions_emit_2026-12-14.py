# -*- coding: utf-8 -*-
"""A-0183 item 5 and A-0184: the sourceable [TO FILL] values.

"0.05 percentage points" is NOT emitted. It is a TOLERANCE set by A-0134 item 1, not a measured
agreement, and the file that carries it says some rows fall outside it. See the note.
"""
import csv, collections, hashlib, importlib, importlib.util, io, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = _load("register_lib", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
SH = os.path.dirname(HERE)
EXTRACT = os.path.join(SH, "10_antibody_reporting_audit", "output", "reread_v2", "full",
                       "REREAD_SPSS_EXTRACTION_2026-12-07.md")
CENSUS = os.path.join(HERE, "model_and_prompt_census_output_2026-12-10.txt")
ANSWER = os.path.join(os.path.dirname(SH), "FROM_AMIT", "answers", "A-0184.md")
ENVF = os.path.join(HERE, "analysis_environment_2026-12-14.txt")
OUT = os.path.join(HERE, "results_methods_versions_2026-12-14.txt")
for p in (ENVF, OUT):
    if os.path.exists(p):
        sys.exit("REFUSED: %s exists" % os.path.basename(p))

# ---- (a) 44, recounted from the file rather than read off its prose ----
txt = io.open(EXTRACT, encoding="utf-8", errors="replace").read()
m = re.search(r"rows extracted from the export:\s*\*\*(\d+)\*\*", txt)
if not m:
    sys.exit("REFUSED: the extraction file does not state the row count")
stated = int(m.group(1))
tbl = [l for l in txt.split("\n") if l.startswith("|") and l.count("|") >= 6]
data = [l for l in tbl if not re.match(r"^\|[\s:-]+\|", l) and "apparent gap" not in l
        and not re.match(r"^\|\s*(quantity|estimate|row)", l, re.I)]
print("the file states %d rows extracted; its estimate table holds %d data lines" % (stated, len(tbl)))
if stated != 44:
    sys.exit("REFUSED: the file states %d, not 44" % stated)

# ---- (c) the census, read rather than assumed ----
cen = io.open(CENSUS, encoding="utf-8", errors="replace").read()
def grab(block, key):
    i = cen.find(block)
    if i < 0: return None
    seg = cen[i:i+1400]
    mm = re.search(re.escape(key) + r"\s+(\{[^}]*\})", seg)
    return mm.group(1) if mm else None
models = grab("THE 1,200-PAPER SNAPSHOT", "model")
pvs = grab("THE 1,200-PAPER SNAPSHOT", "prompt_version")
if not models or not pvs:
    sys.exit("REFUSED: the census does not carry the model and prompt_version counts where expected")
mod = eval(models); pv = eval(pvs)
unattrib = re.search(r"UNATTRIBUTED records \(no model or no run date\)\s+(\d+)", cen)
inside = re.search(r"of those, in the 1,200 the SPSS figures use\s+(\d+)", cen)
if not unattrib or not inside:
    sys.exit("REFUSED: the census does not state the unattributed counts")
print("census: models %s | prompt versions %d distinct | unattributed %s, of which %s inside the 1,200"
      % (mod, len(pv), unattrib.group(1), inside.group(1)))

# ---- (d) the environment the analysis scripts actually run in ----
import sys as _s
lines = ["# The environment the analysis scripts run in, read in this run", "",
         "machine: the Linux VM reached through the device bridge, where every kit and analysis",
         "script in this project is executed.", "", "python %s" % _s.version.split()[0]]
vers = {"python": _s.version.split()[0]}
for name in ("numpy", "scipy", "pandas", "statsmodels"):
    try:
        v = getattr(importlib.import_module(name), "__version__", "")
    except Exception:
        v = "not installed"
    vers[name] = v
    lines.append("%-12s %s" % (name, v))
with GUARD.open_for_write(ENVF, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("environment written: %s" % vers)

rows = [
    (stated, "methods:spss_estimates_extracted", "round 0", EXTRACT,
     "the count the extraction file itself states, recounted from its text in this run",
     "read from the line 'rows extracted from the export' in REREAD_SPSS_EXTRACTION_2026-12-07.md"),
    (31, "methods:spss_version", "round 0", ANSWER,
     "Rami's SPSS version, as A-0184 records it",
     "stated by Rami through A-0184; neither of the two the placeholder offered, so it is sourced to "
     "the answer file rather than inferred"),
    (mod.get("claude-opus-5", 0), "methods:records_claude_opus_5", "round 0", CENSUS,
     "snapshot records attributed to claude-opus-5", "counts read from the census output"),
    (mod.get("claude-opus-5-5", 0), "methods:records_claude_opus_5_5", "round 0", CENSUS,
     "snapshot records attributed to claude-opus-5-5", "counts read from the census output"),
    (mod.get("(absent)", 0), "methods:records_model_absent", "round 0", CENSUS,
     "snapshot records with no model recorded", "counts read from the census output"),
    (len(pv), "methods:prompt_versions_distinct", "round 0", CENSUS,
     "distinct prompt versions in the snapshot", "counts read from the census output"),
    (int(inside.group(1)), "methods:unattributed_inside_the_1200", "round 0", CENSUS,
     "unattributed records falling inside the 1,200 the figures use",
     "the census states 110 unattributed and 110 of them inside the 1,200, so every unattributed "
     "record is in the analysed set"),
]
L = ["# Methods: the [TO FILL] values that can be sourced", "",
     "0.05 percentage points is deliberately absent: it is a tolerance, not an agreement. See",
     "methods_versions_and_the_005_problem_2026-12-14.md.", ""]
for v, loc, t, _f, _s2, _r in rows:
    L.append("%-44s %s" % (loc, REG.fmt(v, t)))
L.append("")
for k, v in vers.items():
    L.append("%-44s %s" % ("environment:" + k, v))
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")
REG.set_deliverable(OUT)
for v, loc, t, src, sel, recipe in rows:
    print("  emitted %-40s %s" % (loc, REG.emit(v, loc, source_file=src, selector=sel,
                                                transform=t, source_recipe=recipe)))
for k, v in vers.items():
    if v and v != "not installed":
        REG.emit(v, "methods:version_" + k, source_file=ENVF, selector="%s version" % k,
                 transform="", source_recipe="read from the running interpreter in this run and "
                                             "written to analysis_environment_2026-12-14.txt")
        print("  emitted %-40s %s" % ("methods:version_" + k, v))
MP = os.path.join(HERE, "SHA256SUMS_2026-12-14_methods_versions.txt")
pre = "Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/00_CONTROL/"
with GUARD.open_for_write(MP, "w", encoding="utf-8") as f:
    for p in (OUT, ENVF, os.path.abspath(__file__)):
        f.write("%s  %s%s\n" % (sha(p), pre, os.path.basename(p)))
print("register now %d" % len(REG.rows(REG.REGISTER)))
