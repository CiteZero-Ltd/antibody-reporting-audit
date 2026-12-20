# -*- coding: utf-8 -*-
"""The number register's emission library, 13 December. A-0168 item 4.

One change from the 12 December b copy, and it is structural rather than behavioural.

A-0168 item 4 adds an eighth column, `source_recipe`: the statement of how a number was computed,
kept apart from `selector`, which says which rows of the source it came from. Until now the two were
one string, because the bootstrap provenance had nowhere else to go: every interval end carries its
replay recipe inside `selector`, after a semicolon. That worked for a reader and not for a checker,
which has to parse prose to find the recipe, and the re-read session is holding 32 antibody-level
ends until it can replay them from a stated recipe rather than from a sentence.

So `emit()` takes `source_recipe` and writes it in its own column, after `sha256_of_source`. A row
without one is still legal, because most numbers are a filter and a rounding and the selector says
so; the column exists for numbers whose value depends on a procedure, which for now means resampled
ends and anything else whose replay needs a seed and a call shape.

The 72 end rows already in the register are moved into the new column by
add_source_recipe_2026-12-13.py, which splits each selector at the marker and refuses unless it
finds exactly 72.

Everything else is the 12 December b library unchanged: the guard is called before every append,
a (printed value, location) pair already on disk is refused, and fmt() prints no percent sign for
the lower end of a range.
"""
import csv, hashlib, importlib.util, inspect, io, os, time

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
REGISTER = os.path.join(SHARE, "FROM_RAMI", "12_manuscript",
                        "numbers_register_2026-12-12.csv")
COLS = ["number_as_printed", "location", "source_file", "selector", "transform",
        "producing_script", "sha256_of_source", "source_recipe", "recomputable",
        "value_raw", "emitted_at"]
# A-0168 item 6. The paper-level block of the 4 December CI table is September's scoring: all 28 of
# its cells equal the kit's september_value column (ci_table_paper_level_is_september_2026-12-13.py).
# A current paper-level figure must come from the kit, so emit() refuses that block as a source.
#
# The refusal keys on the SOURCE FILE together with the row's identity inside it, never on the
# quantity name alone (re-read Q-0071): the same quantities live in the kit under partly different
# names - the kit's `identifies_every_primary` is this table's `all_primaries_identified` - and a
# name-keyed refusal would both block the kit's own legitimate rows and miss a renamed one. The
# seven names below identify rows of THIS file; in it they occur with no estimator but per-paper,
# and the file's other rows, the step and antibody-level ones, are not September's and stay usable.
SEPTEMBER_BLOCK_FILE = "paper_weighted_measures_ci_2026-12-04.csv"
SEPTEMBER_BLOCK_QUANTITIES = ("all_primaries_identified", "all_protocols_complete",
                              "fully_reproducible", "all_protocols_complete_washspec",
                              "all_protocols_complete_washfree", "fully_reproducible_washspec",
                              "fully_reproducible_washfree")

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
         source_recipe="", register=REGISTER):
    """`location` is the section and id only, e.g. "completeness:n_protocols". The deliverable's
    name is prefixed by the library from set_deliverable()."""
    if _deliverable[0] is None:
        raise ValueError("set_deliverable(OUT) must be called before emit(); a row with no "
                         "deliverable is the stale-pointer defect this library exists to prevent")
    if ":" in location and location.split(":", 1)[0].endswith((".txt", ".md", ".csv")):
        raise ValueError("do not put the deliverable's name in location; set_deliverable does it")
    location = "%s:%s" % (_deliverable[0], location)
    return _emit(value, location, source_file, selector, transform, recomputable, register,
                 source_recipe)


def _emit(value, location, source_file=None, selector="", transform="", recomputable=True,
          register=REGISTER, source_recipe=""):
    """Append one register row. Returns the printed form, so a caller can print what it registered
    rather than formatting the same number twice."""
    if source_file and os.path.basename(source_file) == SEPTEMBER_BLOCK_FILE:
        named = [q for q in SEPTEMBER_BLOCK_QUANTITIES if q in (selector or "")]
        if named:
            raise ValueError(
                "refusing %r at %r: it cites the paper-level block of %s, which is September's "
                "scoring and not the current figure - all 28 of its cells equal the kit's "
                "september_value column. Cite paper_level_kit_2026-12-07.csv instead, where this "
                "quantity may carry a different name. (Row identified by %s in this file; the "
                "quantity name alone is not the key, the kit's own rows are not refused.)"
                % (value, location, SEPTEMBER_BLOCK_FILE, ", ".join(named)))
    printed = fmt(value, transform)
    key = (printed, location)
    if key in _seen:
        raise ValueError("two numbers registered at the same location %r: %r" % (location, printed))
    _seen.add(key)
    row = {"number_as_printed": printed, "location": location,
           "source_file": os.path.relpath(source_file, SHARE) if source_file else "",
           "selector": selector, "transform": transform, "producing_script": _caller(),
           "sha256_of_source": _sha(source_file), "source_recipe": source_recipe,
           "recomputable": "yes" if recomputable else "no",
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
