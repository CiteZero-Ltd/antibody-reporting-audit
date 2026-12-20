# -*- coding: utf-8 -*-
"""Gate item A4, revision e: the register's location follows the file this script writes.

Revision e of 2026-12-10. The re-read session found revision d's rows pointing at
methods_sentence_completeness_rules_2026-12-10.txt while this script writes the `d` file, because
the deliverable's name sat in a constant of its own. It now comes from set_deliverable(OUT), so the
pointer and the file are one variable.

Uses register_lib_2026-12-11.py. The letter e was chosen by the pre-write hash guard.

Revision d: every number in the file takes the register's printed form.

Revision d of 2026-12-10 on A-0163 item 4, which rules that every sentence takes the string the
emission library returns and never its own formatting. Revision c did that for the Methods
sentence but not for the "HOW THIS WAS CHECKED" section below it, which still printed 24697 and
3649 unseparated through its own %d, so one file carried both conventions. Both now come from the
register. The letter d was chosen by the pre-write hash guard, not by hand, and this file's writes
go through that guard.

Revision c: the same sentence and rows, writing to its own output paths.

Revision c of 2026-12-10. Revision b inherited revision a's output path and so OVERWROTE
methods_sentence_completeness_rules_2026-12-10.txt, a file hashed an hour earlier. That is the
fifth in-place overwrite of a hashed file in this project in two days and the third of mine today.
Revision a's output was restored by re-running revision a, whose own inputs are unchanged, and it
matches its recorded hash dba8682dbfcaf3ae again.

A revision that regenerates an artefact must write to its own path. This one writes
methods_sentence_completeness_rules_2026-12-10c.txt and numbers_register_2026-12-10b.csv, so no
hashed file is touched. The sentence, the figures and the register rows are identical to b.

Revision b: the same sentence, now emitting its own register rows.

Revision b of 2026-12-10 under A-0160 item 1 and A-0162. The sentence and every figure in it are
unchanged from the hashed revision a; the only addition is that each number it prints is registered
through register_lib_2026-12-10.py at the moment it is computed, with its source file, selector,
transform and that file's sha256 filled by the library. This is the first producing script wired to
emit, and it is the pattern the rest follow.

Gate item A4: the Methods statement of both completeness rules. A-0123 item 2.

The rules are not described from memory or from an A-file. They are stated here and then CHECKED
against the data: the script recomputes pass_september and pass_all_steps for every step row in the
pack from the rule as written below, and compares with the flags the pack already carries. If the
description and the implementation disagree on a single row, the script refuses to emit the
sentence. So the Methods text is provably the rule the figures were computed under.

A-0156 item 6: every column used is printed with its distinct values and counts before use.
"""
import csv, hashlib, importlib.util, io, os, sys
from collections import Counter, defaultdict

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
FR = os.path.join(SHARE, "FROM_RAMI")
PACK = os.path.join(FR, "11_manual_check", "validation", "stats_pack_2026-12-07")
STEPS = os.path.join(PACK, "steps.csv")
PROTO = os.path.join(PACK, "protocols.csv")
OUT = os.path.join(FR, "00_CONTROL",
                   "methods_sentence_completeness_rules_2026-12-10e.txt")

def sha(p):
    h = hashlib.sha256()
    with io.open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

spec = importlib.util.spec_from_file_location(
    "register_lib", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "register_lib_2026-12-11.py"))
REG = importlib.util.module_from_spec(spec); spec.loader.exec_module(REG)
_g = importlib.util.spec_from_file_location("wg", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "write_guard_2026-12-11.py"))
GUARD = importlib.util.module_from_spec(_g); _g.loader.exec_module(GUARD)
REG.REGISTER = os.path.join(FR, "12_manuscript", "numbers_register_2026-12-11.csv")

print("Gate item A4: the two completeness rules, stated and checked")
print("")
for p in (STEPS, PROTO):
    print("  %s  %s" % (sha(p)[:16], os.path.basename(p)))
print("")

steps = list(csv.DictReader(io.open(STEPS, encoding="utf-8")))
protos = list(csv.DictReader(io.open(PROTO, encoding="utf-8")))
print("A-0156 item 6: the columns used, before use")
for col in ("step", "outcome", "essential", "pass_september", "pass_all_steps"):
    c = Counter(r[col] for r in steps)
    print("  %-16s %s" % (col, dict(sorted(c.items())) if len(c) <= 12
                          else "%d distinct" % len(c)))
for col in ("complete_september", "complete_all_steps"):
    print("  %-16s %s" % (col, dict(sorted(Counter(r[col] for r in protos).items()))))
print("  step rows %d, protocols %d" % (len(steps), len(protos)))
print("")

# ---- the rule, as it will be stated in the Methods
def step_passes_september(step, outcome, essential):
    """Washes: described is enough. Essential steps: must be specified. Others: anything but
    'named without parameters' passes, so a step that does not apply to the protocol as written
    does not count against it."""
    if step == "washes":
        return outcome >= 1
    return (outcome == 2) if essential else (outcome != 1)

def step_passes_all_steps(step, outcome, essential):
    """Every applicable step must be specified with its parameters. Washes are not scored."""
    if step == "washes":
        return None
    return outcome == 2

bad = Counter()
examples = defaultdict(list)
for r in steps:
    o, e = int(r["outcome"]), int(r["essential"]) == 1
    got_l = step_passes_september(r["step"], o, e)
    want_l = r["pass_september"] == "1"
    if got_l != want_l:
        bad["pass_september"] += 1
        examples["pass_september"].append((r["step"], o, e, want_l, got_l))
    got_s = step_passes_all_steps(r["step"], o, e)
    want_s = r["pass_all_steps"]
    if got_s is None:
        if want_s != "":
            bad["pass_all_steps: washes should be unscored"] += 1
    elif (want_s == "1") != got_s:
        bad["pass_all_steps"] += 1
        examples["pass_all_steps"].append((r["step"], o, e, want_s, got_s))

print("the rule as written above, recomputed over every step row:")
if bad:
    for k, n in bad.items():
        print("  %-44s %d rows disagree" % (k, n))
        for x in examples[k][:5]:
            print("      step=%s outcome=%s essential=%s stored=%s recomputed=%s" % x)
    sys.exit("REFUSING: the description does not match the implementation, so no sentence is "
             "emitted")
print("  %d step rows, 0 disagreements on pass_september and pass_all_steps" % len(steps))

# ---- and the protocol verdicts follow from the step flags
byprot = defaultdict(list)
for r in steps:
    byprot[r["protocol_key"]].append(r)
pbad = Counter()
for r in protos:
    rs = byprot.get(r["protocol_key"], [])
    if not rs:
        pbad["protocol with no step rows"] += 1
        continue
    l = all(x["pass_september"] == "1" for x in rs)
    s_ = [x for x in rs if x["pass_all_steps"] != ""]
    s = all(x["pass_all_steps"] == "1" for x in s_) if s_ else None
    if (r["complete_september"] == "1") != l:
        pbad["complete_september"] += 1
    if s is not None and (r["complete_all_steps"] == "1") != s:
        pbad["complete_all_steps"] += 1
if pbad:
    for k, n in pbad.items():
        print("  %-44s %d" % (k, n))
    sys.exit("REFUSING: protocol verdicts do not follow from the step flags")
print("  %d protocols, both verdicts follow from the step flags with 0 disagreements"
      % len(protos))
print("")

nsept = sum(1 for r in protos if r["complete_september"] == "1")
nall = sum(1 for r in protos if r["complete_all_steps"] == "1")

# Every number the sentence prints, registered where it is computed. The emitted printed form is
# what goes into the sentence: a first version of this file formatted the sentence separately and
# the register said "3,649" where the sentence said "3649". The library returns the printed string
# precisely so the two cannot differ, and the sentence below now uses the returned values.
REG.set_deliverable(OUT)        # the pointer now follows the file written
P = {}
E = lambda *a, **k: REG.emit(*a, register=REG.REGISTER, **k)
P["n"] = E(len(protos), "completeness:n_protocols", PROTO,
                  "all rows of protocols.csv", "integer")
P["a"] = E(nsept, "completeness:n_complete_september", PROTO,
                  "rows where complete_september == 1", "integer")
P["b"] = E(nall, "completeness:n_complete_all_steps", PROTO,
                  "rows where complete_all_steps == 1", "integer")
P["pa"] = E(100.0 * nsept / len(protos), "completeness:pct_september_unweighted",
                   PROTO, "complete_september == 1 over all rows", "round 1 percent")
P["pb"] = E(100.0 * nall / len(protos), "completeness:pct_all_steps_unweighted",
                   PROTO, "complete_all_steps == 1 over all rows", "round 1 percent")
P["ns"] = E(len(steps), "checked:n_step_rows", STEPS, "all rows of steps.csv",
                   "integer")
print("register rows emitted: %d" % len(P))
print("")

# The counts below are UNWEIGHTED. The paper reports design-weighted estimates (27.2973% and
# 12.9803% in the SPSS output), and an unlabelled 14.2% beside a reported 13.0% would read as a
# contradiction in the same paper. So the sentence names them as unweighted and points at the
# Results for the weighted figures.
sentence = """Protocol completeness was scored under two rules, both reported.

Under the first rule, used throughout the primary analysis, a protocol counts as complete when
every step that applies to it is adequately reported. For washing steps it is enough that washing
is described at all. For the steps that are essential to that technique and preparation, the step
must be specified with its parameters. For the remaining applicable steps, a step counts as
adequately reported unless it is named without any parameters, so that a step the protocol does not
rely on does not count against it. Essentiality was fixed per technique and preparation before
scoring, and for secondary incubation it depends on whether the primary antibodies used were
conjugated.

Under the second, stricter rule, every applicable step except washing must be specified with its
parameters; washing is not scored under this rule.

Of the {n} protocols in the corpus, {a} are complete under the first rule and {b} under the second.
As unweighted counts those are {pa} and {pb}. The figures reported in the Results are
design-weighted and are not these: weighting for the sampling design moves them, and the Results
give them with their standard errors. The two rules differ only in how much detail they demand of a
step, not in which steps apply to a protocol.""".format(**P)

GUARD.open_for_write(OUT).write(
    "Methods statement of the two completeness rules, gate item A4 (A-0123 item 2)\n"
    "generated by %s\n\n" % os.path.basename(__file__)
    + "=" * 78 + "\nFOR THE METHODS, to paste into v0.4 verbatim\n" + "=" * 78 + "\n\n"
    + sentence + "\n\n" + "=" * 78 + "\nHOW THIS WAS CHECKED\n" + "=" * 78 + "\n\n"
    + "The rule above was not transcribed from a decision document. It was written as code and\n"
      "recomputed over all %s step rows and %s protocols in steps.csv (sha256 %s)\n"
      "and protocols.csv (sha256 %s), and it reproduces the pass and\n"
      "complete flags those files already carry with zero disagreements. If the description and\n"
      "the implementation had differed on one row, no sentence would have been emitted.\n"
      % (P["ns"], P["n"], sha(STEPS)[:16], sha(PROTO)[:16]))
print("written %s" % os.path.basename(OUT))
print("")
print(io.open(OUT, encoding="utf-8").read())
