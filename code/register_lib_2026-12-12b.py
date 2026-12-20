# -*- coding: utf-8 -*-
"""
Revision b, the same afternoon. The re-read session found two rows printing 6.4% and 1.3% where the
text prints 6.4 and 1.3: they are the LOWER ends of ranges, and a range carries one percent sign, at
its upper end. Their upper ends were both found, only the lower ends failed, and both of them did.

A-0163 item 4 says the library formats number_as_printed the way the manuscript does, so this is the
library's job and not the caller's. fmt() now understands "range_low" in a transform: with it, a
percent transform prints no sign. Two rows today and two per range for the rest of the Results, so
it is worth the transform rather than a caller remembering each time.

The 11 December library appended to the register with a plain io.open, so the write guard never
saw it. The register had been hashed that morning, and 62 emitted rows then overwrote the hashed
file in place: the sixth such overwrite in the project and the second of mine. The re-read session
caught it within the hour and read the cause as the guard's scope, because A-0156 item 4 names
00_CONTROL and the validation folders. That is the wording, but not this guard: its GUARDED tuple
has covered 12_manuscript since it was written. The guard was not out of scope. It was not called.

Three changes here, and the first is the one that matters.

1. emit() calls the guard before it appends. A register that has been hashed refuses the next
   append instead of silently breaking its own fingerprint, which is the one failure mode a file
   whose purpose is provenance cannot have.
2. The register is numbers_register_2026-12-12.csv. The 11 December file is restored to its hashed
   bytes, 725febbf6691049d, and the 68 rows accumulated by 15:56 were carried over to the new path
   byte for byte, so no row and no emitted_at was regenerated.
3. emit() refuses a (printed value, location) pair the register on disk already holds, not only one
   this process has seen. The carry-over makes a re-run of an already-emitted batch possible, and
   duplicate rows in a register are worse than a refusal.

The producing scripts hashed before this file import the 11 December library and would append to the
restored file. They are superseded by their b copies and must not be re-run.

The number register's emission library, 11 December. A-0129 item 1, A-0160 item 1, gate A1.

Dated 11 December rather than lettered: the letter suffix of A-0152 item 5 is for a same-day
revision, and this is a new day's file. The 10 December library stays byte-unchanged and hashed.

The change. The re-read session found that every row's `location` named
methods_sentence_completeness_rules_2026-12-10.txt while the sentence had moved to the `d` letter,
so the pointer was stale and their location check read 4 of 6 rather than 6 of 6. The cause was a
caller holding the deliverable's name in a constant that did not follow the file it wrote.

A caller can no longer name the deliverable. It calls set_deliverable(OUT) with the same path it
writes, and emit() takes only the section and id; the library prefixes the basename of that path.
So the register's pointer and the file written come from one variable and cannot drift. emit()
refuses to run before set_deliverable, because a row with no deliverable is the defect this fixes.

That is the second drift between the register and the text that the checker caught in two days,
the first being the thousands separator. Both were cheap at six rows and would not be at four
hundred, which is the case for the library owning the format and the location rather than the
callers.

The number register's emission library. A-0129 item 1, A-0160 item 1, gate item A1.

A producing script imports this and calls emit() for every number it puts into a deliverable. The
row carries A-0129 item 1's seven columns, and four of them are filled by this library rather than
by the caller, because those four are the ones a hand-kept register gets wrong:

  producing_script   the caller's own file name, read from the stack, not passed in
  sha256_of_source   hashed here, from the file on disk, at emission time
  emitted_at         the clock, read here
  number_as_printed  formatted here from the value and the transform, so the register's text and
                     the deliverable's text cannot differ

The caller supplies what only it knows: the value, where the number will appear, which file and
which rows it came from, and the transform.

One design point, stated because it is not obvious. A-0160 item 1 says the checker matches by
location in the latest v0.4 export. A producing script cannot know a v0.4 line number: its sentence
is not in v0.4 until Amit pastes it, and the line moves whenever he edits above it. So `location`
is LOGICAL, the deliverable file plus a sentence id, and the checker resolves it to a v0.4 line by
finding the sentence. A row whose sentence is not yet in v0.4 is reported as "not yet pasted", which
is a true statement about the draft rather than a missing number.

`recomputable` is "no" for a number quoted from another study, with the reference in `selector`.
Those rows exist so a citation is never mistaken for an unchecked result of ours.
"""
import csv, hashlib, importlib.util, inspect, io, os, time

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
REGISTER = os.path.join(SHARE, "FROM_RAMI", "12_manuscript",
                        "numbers_register_2026-12-12.csv")
COLS = ["number_as_printed", "location", "source_file", "selector", "transform",
        "producing_script", "sha256_of_source", "recomputable", "value_raw", "emitted_at"]
_seen = set()
_deliverable = [None]


_guard_mod = [None]
def _guard():
    """The write guard, loaded by path because its name has dashes. Called before every append:
    an append to a hashed register must be refused, not performed."""
    if _guard_mod[0] is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "write_guard_2026-12-11.py")
        spec = importlib.util.spec_from_file_location("wg_for_register", p)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        _guard_mod[0] = m
    return _guard_mod[0]

def set_deliverable(path):
    """The file this script writes. Every location is prefixed with its basename, so the
    register's pointer cannot name a file the script did not write."""
    _deliverable[0] = os.path.basename(path)
    return _deliverable[0]

def _sha(p):
    if not p or not os.path.exists(p):
        return ""
    h = hashlib.sha256()
    with io.open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def _caller():
    for fr in inspect.stack()[1:]:
        f = os.path.basename(fr.filename)
        if f != os.path.basename(__file__):
            return f
    return "unknown"

def fmt(value, transform):
    """The printed form, derived from the transform so the register and the text agree."""
    t = (transform or "").strip()
    if t.startswith("round "):
        try:
            dp = int(t.split()[1])
        except (IndexError, ValueError):
            dp = 0
        s = "%.*f" % (dp, float(value))
    elif t == "integer":
        s = format(int(round(float(value))), ",")
    else:
        s = str(value)
    pct = "percent" in t or t.endswith("pct")
    if "range_low" in t:
        # the lower end of a printed range: the manuscript puts the sign on the upper end only
        pct = False
    return s + ("%" if pct else "")

def emit(value, location, source_file=None, selector="", transform="", recomputable=True,
         register=REGISTER):
    """`location` is the section and id only, e.g. "completeness:n_protocols". The deliverable's
    name is prefixed by the library from set_deliverable()."""
    if _deliverable[0] is None:
        raise ValueError("set_deliverable(OUT) must be called before emit(); a row with no "
                         "deliverable is the stale-pointer defect this library exists to prevent")
    if ":" in location and location.split(":", 1)[0].endswith((".txt", ".md", ".csv")):
        raise ValueError("do not put the deliverable's name in location; set_deliverable does it")
    location = "%s:%s" % (_deliverable[0], location)
    return _emit(value, location, source_file, selector, transform, recomputable, register)


def _emit(value, location, source_file=None, selector="", transform="", recomputable=True,
          register=REGISTER):
    """Append one register row. Returns the printed form, so a caller can print what it registered
    rather than formatting the same number twice."""
    printed = fmt(value, transform)
    key = (printed, location)
    if key in _seen:
        raise ValueError("two numbers registered at the same location %r: %r" % (location, printed))
    _seen.add(key)
    row = {"number_as_printed": printed, "location": location,
           "source_file": os.path.relpath(source_file, SHARE) if source_file else "",
           "selector": selector, "transform": transform, "producing_script": _caller(),
           "sha256_of_source": _sha(source_file), "recomputable": "yes" if recomputable else "no",
           "value_raw": repr(value), "emitted_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _guard().check(register)
    if any(r["number_as_printed"] == printed and r["location"] == location
           for r in rows(register)):
        raise ValueError("the register on disk already holds %r at %r; a producing script has been "
                         "re-run, and a duplicate row is worse than this refusal"
                         % (printed, location))
    new = not os.path.exists(register)
    with io.open(register, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS)
        if new:
            w.writeheader()
        w.writerow(row)
    return printed

def cite(value, location, reference, transform=""):
    """A number quoted from another study. Never recomputable; the reference goes in selector."""
    return emit(value, location, source_file=None, selector=reference, transform=transform,
                recomputable=False)

def rows(register=REGISTER):
    if not os.path.exists(register):
        return []
    return list(csv.DictReader(io.open(register, encoding="utf-8")))
