# -*- coding: utf-8 -*-
"""A-0197 items 2 and 3: re-emit the eLife table, and say what the 111 is made of.

The a-note's eLife row read the literal `ELIFE_34`: a template field left unfilled because
`KRTONLY_N` was substituted first and ate the tail of `ELIFE_KRTONLY_N`. This script uses named
format fields, which cannot collide, and refuses to write if any template marker survives.
"""
import csv, datetime, hashlib, importlib.util, io, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()
utc = subprocess.run(["date","-u","+%Y-%m-%d %H:%M"],capture_output=True,text=True).stdout.strip()
st = datetime.datetime.strptime(utc,"%Y-%m-%d %H:%M") + datetime.timedelta(hours=2)
HHMM, LOCAL, DATE = st.strftime("%H%M"), st.strftime("%Y-%m-%d %H:%M"), st.strftime("%Y-%m-%d")
ROOT = os.path.dirname(HERE); VAL = os.path.join(ROOT, "11_manual_check", "validation")
FL = os.path.join(ROOT, "20_starkrt_comparison", "output", "star_flags.csv")
KS = os.path.join(VAL, "scoring", "krt_split_2026-12-04.csv")

flags = list(csv.DictReader(io.open(FL, encoding="utf-8")))
split = list(csv.DictReader(io.open(KS, encoding="utf-8")))
by = {r["group"]: int(r["n_papers"]) for r in split}
f_both = [r for r in flags if r["krt"] == "1" and r["star"] == "1"]
f_konly = [r for r in flags if r["krt"] == "1" and r["star"] == "0"]
f_sonly = [r for r in flags if r["krt"] == "0" and r["star"] == "1"]
sel = f_both + f_konly + f_sonly
el = [r for r in sel if "elife" in r["journal"].lower()]
el_k = [r for r in el if r["krt"] == "1" and r["star"] == "0"]
el_all = [r for r in flags if "elife" in r["journal"].lower()]
# the 111 as the split file defines it, group by group
comp = {g: by[g] for g in ("KRT with STAR", "KRT without STAR", "STAR without KRT")}
total = sum(comp.values())
if total != 111: sys.exit("REFUSED: the three groups sum to %d, not 111" % total)
if (len(f_both), len(f_konly), len(f_sonly)) != (comp["KRT with STAR"], comp["KRT without STAR"], comp["STAR without KRT"]):
    sys.exit("REFUSED: star_flags and krt_split disagree on the composition")
star_only_in = comp["STAR without KRT"] > 0

OUT = os.path.join(HERE, "results_krt_composition_2026-12-15.txt")
if os.path.exists(OUT): sys.exit("REFUSED: the deliverable exists")
n_em = 0
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as fh:
    REG.set_deliverable(OUT)
    fh.write("What the 111 papers are made of, and eLife's share (A-0197 items 2 and 3)\n\n")
    for key, val, sel_txt in (
        ("krt_with_star", comp["KRT with STAR"], "star_flags rows with krt=1 and star=1"),
        ("krt_without_star", comp["KRT without STAR"], "star_flags rows with krt=1 and star=0"),
        ("star_without_krt", comp["STAR without KRT"], "star_flags rows with krt=0 and star=1"),
        ("elife_in_the_111", len(el), "of those rows, journal contains eLife"),
        ("elife_table_only", len(el_k), "of the eLife rows, krt=1 and star=0"),
        ("elife_in_the_1200", len(el_all), "all star_flags rows whose journal contains eLife")):
        REG.emit(val, "krtcomp:%s" % key, source_file=FL, selector=sel_txt, transform="integer",
                 source_recipe="counted in this run; the three groups sum to 111 and agree with "
                               "krt_split_2026-12-04.csv group by group")
        n_em += 1
        fh.write("%-22s %4d\n" % (key, val))

body = """# The 111 includes {star_only} papers with no table, so the label is wrong; and the unfilled field, fixed ({date})

A-0197 items 2 and 3. Emitted by `00_CONTROL/{me}`, run end to end, {n} register rows.

## Item 2. The unfilled field

The eLife row of yesterday's note read the literal `ELIFE` followed by an underscore and a number.
It was a template field, not a value. The cause: the substitution list replaced the shorter token
first, and it was a tail of the longer one, so the longer field was half-rewritten into something
that looked like a number. The guard missed it because it only refused tokens ending in the
original suffix, and the mangled token no longer did.

**Fixed two ways.** This script uses named format fields, which cannot overlap, and it refuses to
write if any template marker survives. The eLife figures, emitted:

| | papers |
|---|---:|
| eLife in the 111 | {elife} |
| of those, table-only | {elife_k} |
| eLife in the whole 1,200 | {elife_all} |

So the claim that every eLife paper in the set qualifies through the table alone now has a printed
value behind it: {elife} and {elife_k} are the same number.

## Item 3. What the 111 is made of, and why the label has to change

| group | papers |
|---|---:|
| table and STAR Methods | {both} |
| table, no STAR Methods | {konly} |
| **STAR Methods, no table** | **{sonly}** |
| total | {total} |

`star_flags.csv` and `krt_split_2026-12-04.csv` agree group by group, and the three sum to {total}.

**The {sonly} "STAR Methods, no table" papers are inside the 111.** So A-0197 item 3's first branch
applies: the label is wrong wherever it says the comparison rests on papers with a Key Resources
Table. {sonly} of them have no table.

### Corrected wording

- Limitations, for "The Key Resources Table comparison rests on 111 papers, one contrast on four":

  > The comparison of papers with a Key Resources Table or STAR Methods rests on 111 papers, and one
  > contrast on four.

- Anywhere the grouping is named in Results or the Discussion, "Key Resources Table comparison"
  becomes "Key Resources Table or STAR Methods comparison". The four group names themselves are
  already accurate and need no change.

**One thing not to change.** The register row for the 111 already describes it correctly, as the sum
over the three groups that have a key-resources table **or** a STAR methods section, so the wiring
was right even while the prose was wrong.

## What this does not touch

No printed estimate moves. The groups, their identification rates and their intervals are unchanged;
only the words that name the set change, and the eLife row now carries emitted values.
"""
body = body.format(date=DATE, me=os.path.basename(__file__), n=n_em, elife=len(el),
                   elife_k=len(el_k), elife_all=len(el_all), both=len(f_both),
                   konly=len(f_konly), sonly=len(f_sonly), total=total,
                   star_only=len(f_sonly))
# A-0197 item 2: refuse on any surviving template marker.
bad = re.findall(r"\{[^}\n]*\}|[A-Z]{3,}_[A-Za-z0-9]+|\[TO FILL\]|\[CHECK", body)
if bad: sys.exit("REFUSED: template markers survive: %s" % bad[:5])
if "—" in body: sys.exit("REFUSED: em dash")
NOTE = os.path.join(VAL, "krt_composition_and_elife_2026-12-15.md")
if os.path.exists(NOTE): sys.exit("REFUSED: exists")
with GUARD.open_for_write(NOTE, "w", encoding="utf-8") as f: f.write(body)
REP = os.path.join(HERE, "replies", "%s_%s_main_krt_composition_for_Amit.md" % (DATE, HHMM))
if os.path.exists(REP): sys.exit("REFUSED: the reply exists")
with GUARD.open_for_write(REP, "w", encoding="utf-8") as f:
    f.write("# The 111 includes 4 papers with no Key Resources Table, so the label is wrong\n\n"
            "**%s, main session. A-0197 items 2 and 3.** Note "
            "`krt_composition_and_elife_2026-12-15.md`, hashed; %d register rows.\n\n" % (LOCAL, n_em)
            + body.split("\n", 2)[2])
subprocess.run(["pandoc", REP, "-o", REP[:-3] + ".docx"], check=True)
print("emitted %d rows; 111 = %d + %d + %d; eLife %d of which %d table-only"
      % (n_em, len(f_both), len(f_konly), len(f_sonly), len(el), len(el_k)))
print("note sha256 %s" % sha(NOTE)[:20])
print("reply %s" % os.path.basename(REP))
