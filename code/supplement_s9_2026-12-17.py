# -*- coding: utf-8 -*-
"""A-0207 item 5: S9, the variance partition, on the 24,697-step refit.

The share and ICC columns are already in the register from 14 December. The fit statistics are not,
so AIC for the lme4 models and logLik for the ordinal ones are emitted here from the same two source
files, and then the table is written into the supplement from register rows only. Values reach disk
before any exit.
"""
import csv, importlib.util, io, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE); SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/s9_values_2026-12-17.txt")
def find(name):
    out = [l for l in subprocess.run(["find", SHARE, "-name", name], capture_output=True,
                                     text=True).stdout.split("\n") if l.strip()]
    return out[0] if out else None
VR, OR_ = find("b13_variance_refit_results_2026-12-14.csv"), find("b13_section9_ordinal_partition_2026-12-14.csv")
vr = list(csv.DictReader(io.open(VR, encoding="utf-8", errors="replace")))
orr = list(csv.DictReader(io.open(OR_, encoding="utf-8", errors="replace")))
SLUG = {"M0 empty": "m0_empty", "M1 + step": "m1_step", "M2 + step + technique": "m2_step_technique",
        "M3 + step + technique + field": "m3_step_technique_field",
        "M4 + sampling cells (nAGQ=0)": "m4_sampling_cells"}
io.open(WORK, "w", encoding="utf-8").write("vr %d rows, models %s\nor %d rows, models %s\n"
    % (len(vr), [r["model"] for r in vr], len(orr), [r["model"] for r in orr]))
print("working values: %s" % WORK)
unknown = [r["model"] for r in vr if r["model"] not in SLUG]
if unknown:
    raise SystemExit("REFUSED: unmapped model names %s; values in %s" % (unknown, WORK))
if not os.path.exists(SUP):
    raise SystemExit("REFUSED: the supplement file is missing; values in %s" % WORK)

REG.set_deliverable(SUP)
recipe = ("the 24,697-step refit: b13_variance_refit_results_2026-12-14.csv for the lme4 models and "
          "b13_section9_ordinal_partition_2026-12-14.csv for the ordinal ones. The share and ICC "
          "columns were emitted on 14 December; only the fit statistics are added here.")
n = 0
for r in vr:
    REG.emit(float(r["AIC"]), "s9:%s_%s_aic" % (r["outcome"], SLUG[r["model"]]), source_file=VR,
             selector="outcome == %s, model == %s, AIC" % (r["outcome"], r["model"]),
             transform="round 0", source_recipe=recipe); n += 1
for r in orr:
    slug = "o0_empty" if r["model"].startswith("O0") else "o3_step_technique_field"
    REG.emit(float(r["logLik"]), "s9:ordinal_%s_loglik" % slug, source_file=OR_,
             selector="ordinal model %s, log likelihood" % r["model"],
             transform="round 0", source_recipe=recipe); n += 1
REG.emit(float(vr[0]["n_obs"]), "s9:n_obs", source_file=VR,
         selector="step observations in the refit", transform="integer", source_recipe=recipe); n += 1
print("emitted %d fit-statistic rows" % n)

R = {x["location"].split(":", 1)[1]: x["number_as_printed"]
     for x in csv.DictReader(io.open(os.path.join(ROOT, "12_manuscript",
                                                  "numbers_register_2026-12-12.csv"), encoding="utf-8"))
     if ":" in x["location"]}
COLS = ["share_fixed", "share_journal", "share_paper", "share_protocol", "share_within",
        "icc_journal", "icc_paper_incl_journal", "icc_protocol_incl_above"]
def cell(outcome, model, col):
    for key in ("results9:%s_%s_%s" % (outcome, model, col),
                "results9:%s_%s_nagq0_%s" % (outcome, model.replace("_sampling_cells", ""), col),
                "results9:%s_%s_%s" % (outcome, model, col.replace("icc_", "icc_"))):
        if key in R: return R[key]
    for k, v in R.items():
        if k.startswith("results9:%s_%s" % (outcome, model)) and k.endswith(col): return v
    return "-"
lines = ["", "---", "", "## Supplementary tables", "",
         "### Table S9. Variance partition, latent-scale shares (per cent)", "",
         "The %s-step refit, replacing September's fit. Random intercepts for journal, paper within "
         "journal and protocol within paper; logistic residual pi^2/3. The [S29] label is dropped: "
         "these are the models now in the paper." % R.get("s9:n_obs", "-"), "",
         "| Model | Fixed | Journal | Paper | Protocol in paper | Between steps in protocol | "
         "ICC journal | ICC paper | ICC protocol | Fit |", "|---|---|---|---|---|---|---|---|---|---|"]
for outcome, label in (("described", "Steps described"), ("specified", "Steps specified")):
    lines.append("| **%s** | | | | | | | | | |" % label)
    for r in vr:
        if r["outcome"] != outcome: continue
        slug = SLUG[r["model"]]
        vals = [cell(outcome, slug, c) for c in COLS]
        lines.append("| %s | %s | AIC %s |" % (r["model"], " | ".join(vals),
                                               R.get("s9:%s_%s_aic" % (outcome, slug), "-")))
lines.append("| **Ordinal (not stated < named only < specified)** | | | | | | | | | |")
for r in orr:
    slug = "o0_empty" if r["model"].startswith("O0") else "o3_step_technique_field"
    vals = [cell("ordinal", slug, c) for c in COLS]
    lines.append("| %s | %s | logLik %s |" % (r["model"], " | ".join(vals),
                                              R.get("s9:ordinal_%s_loglik" % slug, "-")))
lines += ["", "Rows: `results9:<outcome>_<model>_<column>` for the shares and ICCs, "
          "`s9:<outcome>_<model>_aic` and `s9:ordinal_<model>_loglik` for the fit statistics, "
          "`s9:n_obs` for the observation count.",
          "Sources: `%s`, `%s`." % (os.path.basename(VR), os.path.basename(OR_)), ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S9 appended: %s is now %d bytes" % (os.path.relpath(SUP, SHARE), os.path.getsize(SUP)))
miss = sum(1 for l in lines if "| - |" in l or l.endswith("- |"))
print("cells that could not be filled from the register: %d" % miss)
