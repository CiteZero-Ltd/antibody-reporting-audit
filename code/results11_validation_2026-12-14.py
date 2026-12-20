# -*- coding: utf-8 -*-
"""Results 11, the blind comparison on 30 papers, wired to the register (A1, A-0175 step 5).

Every number is computed here from `blind30_cells.csv` and `_blind30_structure.json` and then
VERIFIED against the all30 table of `BLIND30_SCORING_2026-12-03.md` before anything is written. If
any value disagrees the script refuses and writes nothing. The adjudication sheets are never opened.
"""
import csv, io, importlib.util, json, os, re, sys
from scipy.stats import beta

HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = os.path.dirname(os.path.dirname(HERE))
VALID = os.path.join(os.path.dirname(HERE), "11_manual_check", "validation")
SCOR = os.path.join(VALID, "scoring")
PACK = os.path.join(VALID, "stats_pack_2026-12-07b")
CELLS = os.path.join(PACK, "blind30_cells.csv")
STRUCT = os.path.join(SCOR, "_blind30_structure.json")
PROSE = os.path.join(SCOR, "BLIND30_SCORING_2026-12-03.md")
OUT = os.path.join(HERE, "results_section_11_validation_2026-12-14.txt")

def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m

REG = _load("reg", os.path.join(HERE, "register_lib_2026-12-13.py"))

# ---- A-0212 item 1.3: a NumPy scalar must never reach the register as its repr ----
_reg_emit_raw = REG.emit
def _reg_emit_numeric(value, *a, **k):
    try:
        value = float(value)
    except (TypeError, ValueError):
        pass
    return _reg_emit_raw(value, *a, **k)
REG.emit = _reg_emit_numeric
# ---- end ----

GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))

FIELDS = ["supplier", "catalogue", "clone", "RRID", "dilution stated", "missing rows"]
RECIPE = ("Clopper-Pearson exact 95 per cent interval on the binomial proportion, "
          "scipy.stats.beta.ppf(0.025, k, n-k+1) and beta.ppf(0.975, k+1, n-k), "
          "zero and n handled as 0 and 1 (A-0113).")

def cp(k, n):
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1) * 100
    hi = 100.0 if k == n else beta.ppf(0.975, k + 1, n - k) * 100
    return lo, hi

cells = {r["field_compared"]: r for r in csv.DictReader(io.open(CELLS, encoding="utf-8"))
         if r["subset"] == "all30"}
struct = json.load(io.open(STRUCT, encoding="utf-8"))
missing = [f for f in FIELDS if f not in cells]
if missing:
    sys.exit("REFUSED: blind30_cells.csv has no all30 row for %s" % missing)

computed = {}
for f in FIELDS:
    r = cells[f]
    n = int(r["n_compared"]); ag = int(r["agreements"])
    mk = int(r["machine_errors_total"]); hk = int(r["human_errors_total"])
    mlo, mhi = cp(mk, n); hlo, hhi = cp(hk, n)
    computed[f] = dict(n=n, agreements=ag, agree_pct=100.0 * ag / n,
                       m_k=mk, m_pct=100.0 * mk / n, m_lo=mlo, m_hi=mhi,
                       h_k=hk, h_pct=100.0 * hk / n, h_lo=hlo, h_hi=hhi,
                       both_ok=int(r["both_acceptable"]),
                       artefacts=int(r["pairing_artefacts_excluded"]))

# ---- verification against the 3 December prose table, all30 block ------------------------------
rows = [l for l in io.open(PROSE, encoding="utf-8").read().split("\n") if l.startswith("| ")]
pub = {}
for l in rows:
    c = [x.strip() for x in l.strip("|").split("|")]
    if len(c) == 10 and c[0] in FIELDS and c[0] not in pub:
        def two(s):
            m = re.search(r"([\d.]+)\s*\[([\d.]+),\s*([\d.]+)\]", s)
            return (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None
        pub[c[0]] = dict(n=int(c[1]), agreements=int(c[2]), agree_pct=float(c[3]),
                         m_k=int(c[4]), m=two(c[5]), h_k=int(c[6]), h=two(c[7]),
                         both_ok=int(c[8]), artefacts=int(c[9]))
bad = []
for f in FIELDS:
    p, q = pub.get(f), computed[f]
    if p is None:
        bad.append("%s: no published row parsed" % f)
        continue
    for k in ("n", "agreements", "m_k", "h_k", "both_ok", "artefacts"):
        if p[k] != q[k]:
            bad.append("%s %s: published %s, computed %s" % (f, k, p[k], q[k]))
    if round(q["agree_pct"], 2) != p["agree_pct"]:
        bad.append("%s agreement: published %s, computed %.2f" % (f, p["agree_pct"], q["agree_pct"]))
    for tag, pv, cvs in (("machine", p["m"], (q["m_pct"], q["m_lo"], q["m_hi"])),
                         ("human", p["h"], (q["h_pct"], q["h_lo"], q["h_hi"]))):
        for i, name in enumerate(("percent", "ci low", "ci high")):
            if round(cvs[i], 2) != pv[i]:
                bad.append("%s %s %s: published %s, computed %.2f" % (f, tag, name, pv[i], cvs[i]))
if bad:
    print("REFUSED: the computed table does not reproduce the 3 December table. Nothing written.")
    for b in bad:
        print("   ", b)
    sys.exit(1)
print("verification: all %d fields reproduce the 3 December table exactly" % len(FIELDS))

# ---- the deliverable ---------------------------------------------------------------------------
L = []
L.append("Results 11. Validation of the reading: a blind comparison on 30 papers")
L.append("")
L.append("Design. %d papers were drawn for blind coding. Up to ten primary antibodies per paper were"
         % struct["papers"])
L.append("sampled at random from the model's extraction, giving a frame of %d antibodies. A hand"
         % struct["frame"])
L.append("coder coded them without seeing the model's values; where the two disagreed an adjudicator")
L.append("ruled on each item against the paper, blind to which value came from which source. Of %d"
         % struct["pairs"])
L.append("antibodies paired on both sides, %d items were adjudicated, and %d were set aside as"
         % (struct["items"], struct["artefacts"]))
L.append("pairing artefacts.")
L.append("")
L.append("| Field | Compared | Agreement | Model errors, % [95% CI] | Hand-coder errors, % [95% CI] |")
L.append("|---|---|---|---|---|")
for f in FIELDS:
    q = computed[f]
    L.append("| %s | %d | %.1f%% | %.1f [%.1f-%.1f] | %.1f [%.1f-%.1f] |"
             % (f[0].upper() + f[1:], q["n"], q["agree_pct"],
                q["m_pct"], q["m_lo"], q["m_hi"], q["h_pct"], q["h_lo"], q["h_hi"]))
L.append("")
L.append("Intervals are Clopper-Pearson exact, as A-0113 names. The model made fewer errors than the")
L.append("hand coder on five of the six fields; RRID is the exception, with %d model errors against %d,"
         % (computed["RRID"]["m_k"], computed["RRID"]["h_k"]))
L.append("and there the intervals overlap almost completely, so it is not evidence of much.")
L.append("")
body = "\n".join(L)
if u"—" in body:
    sys.exit("REFUSED: em dash")

REG.set_deliverable(OUT)
n = 0
for key, val, sel in (("n_papers", struct["papers"], "_blind30_structure.json papers"),
                      ("n_frame", struct["frame"], "_blind30_structure.json frame"),
                      ("n_pairs", struct["pairs"], "_blind30_structure.json pairs"),
                      ("n_items_adjudicated", struct["items"], "_blind30_structure.json items"),
                      ("n_pairing_artefacts", struct["artefacts"], "_blind30_structure.json artefacts")):
    REG.emit(val, "results11:%s" % key, source_file=STRUCT, selector=sel, transform="integer")
    n += 1
SLUG = {"supplier": "supplier", "catalogue": "catalogue", "clone": "clone", "RRID": "rrid",
        "dilution stated": "dilution_stated", "missing rows": "missing_rows"}
for f in FIELDS:
    q = computed[f]
    s = SLUG[f]
    base = "blind30_cells.csv, subset all30, field_compared == %r" % f
    REG.emit(q["n"], "results11:%s_n_compared" % s, source_file=CELLS, selector=base, transform="integer")
    REG.emit(q["agreements"], "results11:%s_agreements" % s, source_file=CELLS, selector=base, transform="integer")
    REG.emit(q["agree_pct"], "results11:%s_agreement_pct" % s, source_file=CELLS,
             selector=base + ", agreements / n_compared", transform="round 1")
    REG.emit(q["m_k"], "results11:%s_model_errors" % s, source_file=CELLS, selector=base, transform="integer")
    REG.emit(q["m_pct"], "results11:%s_model_error_pct" % s, source_file=CELLS,
             selector=base + ", machine_errors_total / n_compared", transform="round 1")
    REG.emit(q["m_lo"], "results11:%s_model_error_ci_low" % s, source_file=CELLS, selector=base,
             transform="round 1", source_recipe=RECIPE)
    REG.emit(q["m_hi"], "results11:%s_model_error_ci_high" % s, source_file=CELLS, selector=base,
             transform="round 1", source_recipe=RECIPE)
    REG.emit(q["h_k"], "results11:%s_human_errors" % s, source_file=CELLS, selector=base, transform="integer")
    REG.emit(q["h_pct"], "results11:%s_human_error_pct" % s, source_file=CELLS,
             selector=base + ", human_errors_total / n_compared", transform="round 1")
    REG.emit(q["h_lo"], "results11:%s_human_error_ci_low" % s, source_file=CELLS, selector=base,
             transform="round 1", source_recipe=RECIPE)
    REG.emit(q["h_hi"], "results11:%s_human_error_ci_high" % s, source_file=CELLS, selector=base,
             transform="round 1", source_recipe=RECIPE)
    n += 11
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    f.write(body)
print("written: %s (%d bytes)" % (os.path.basename(OUT), os.path.getsize(OUT)))
print("registered %d rows for Results 11" % n)
