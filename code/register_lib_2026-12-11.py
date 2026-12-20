# -*- coding: utf-8 -*-
"""The number register's emission library, 11 December. A-0129 item 1, A-0160 item 1, gate A1.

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
import csv, hashlib, inspect, io, os, time

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
REGISTER = os.path.join(SHARE, "FROM_RAMI", "12_manuscript",
                        "numbers_register_2026-12-11.csv")
COLS = ["number_as_printed", "location", "source_file", "selector", "transform",
        "producing_script", "sha256_of_source", "recomputable", "value_raw", "emitted_at"]
_seen = set()
_deliverable = [None]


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
    return s + ("%" if "percent" in t or t.endswith("pct") else "")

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
