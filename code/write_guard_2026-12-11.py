# -*- coding: utf-8 -*-
"""The pre-write hash guard. Gate item A2, A-0156 item 4, approved first in A-0163 item 1.

Why it exists. A hashed file must not change: A-0124 item 2 says so, and A-0152 item 5 gives the
fix, a letter-suffixed copy. The rule was broken five times in two days, three of them by me on
10 December, once while building the register whose purpose is to make the numbers trustworthy.
Each time the rule was known and the intent was right; what was missing was anything that checked
before the bytes went down.

What it does. Before a script writes into 00_CONTROL or a validation folder, it asks whether the
target path appears in any SHA256SUMS_* manifest. If it does, the write is refused and the message
names the next free letter to use instead. The check is on the PATH, not on the content, so it fires
even when the new bytes would be identical, because a script that rewrites a hashed file has already
lost the property the hash was recorded for.

How a script uses it, one line at the top and one call before each write:

    import write_guard_2026-12-11 as guard      # via importlib, the name has dashes
    guard.check(path)                            # raises WriteRefused if path is hashed
    with guard.open_for_write(path) as f: ...    # or this, which checks then opens

A guard that can be forgotten is the problem it solves, so `open_for_write` is the one to use.

What it deliberately does not do. It does not look at file contents, it does not stop a write
outside the two guarded trees, and it cannot stop a shell redirect. It is a guard on this project's
Python, which is where all five failures happened.
"""
import io, os, re

HOME = os.path.expanduser("~")
SHARE = os.path.join(HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
CTRL = os.path.join(SHARE, "FROM_RAMI", "00_CONTROL")
GUARDED = (os.path.join(SHARE, "FROM_RAMI", "00_CONTROL"),
           os.path.join(SHARE, "FROM_RAMI", "11_manual_check", "validation"),
           os.path.join(SHARE, "FROM_RAMI", "12_manuscript"))
LETTERED = re.compile(r"^(?P<stem>.*?)(?P<date>\d{4}-\d{2}-\d{2})(?P<letter>[a-z]?)(?P<ext>\.[^.]*)$")

class WriteRefused(Exception):
    pass

def _manifest_entries():
    """basename -> list of manifests naming it. Read fresh each call: a manifest written a minute
    ago must count, which a cached table would miss."""
    out = {}
    for f in sorted(os.listdir(CTRL)):
        if not (f.startswith("SHA256SUMS_") and f.endswith(".txt")):
            continue
        for ln in io.open(os.path.join(CTRL, f), encoding="utf-8", errors="replace"):
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            parts = ln.split(None, 1)
            if len(parts) == 2:
                out.setdefault(os.path.basename(parts[1].strip()), []).append(f)
    return out

def is_guarded(path):
    p = os.path.abspath(path)
    return any(p.startswith(g + os.sep) for g in GUARDED)

def next_letter(path, entries=None):
    """The letter after the highest already hashed, per A-0161 item 2: never a fixed letter."""
    entries = entries if entries is not None else _manifest_entries()
    base = os.path.basename(path)
    m = LETTERED.match(base)
    if not m:
        stem, ext = os.path.splitext(base)
        return "%s_b%s" % (stem, ext)
    # A letter is taken if a manifest names it OR a file of that name sits on disk. The manifest
    # alone is not enough: an unhashed working file of that name would be silently clobbered by the
    # path this function proposes, which is the same class of loss the guard exists to prevent.
    taken = set()
    d = os.path.dirname(os.path.abspath(path)) or "."
    try:
        ondisk = os.listdir(d)
    except OSError:
        ondisk = []
    for name in ondisk:
        mm = LETTERED.match(name)
        if mm and mm.group("stem") == m.group("stem") and mm.group("date") == m.group("date") \
                and mm.group("ext") == m.group("ext"):
            taken.add(mm.group("letter") or "")
    for name in entries:
        mm = LETTERED.match(name)
        if mm and mm.group("stem") == m.group("stem") and mm.group("date") == m.group("date") \
                and mm.group("ext") == m.group("ext"):
            taken.add(mm.group("letter") or "")
    for c in "bcdefghijklmnopqrstuvwxyz":
        if c not in taken:
            return "%s%s%s%s" % (m.group("stem"), m.group("date"), c, m.group("ext"))
    raise WriteRefused("every letter b to z is taken for %s" % base)

def check(path):
    """Raise WriteRefused if the path is hashed. Returns the path unchanged otherwise."""
    if not is_guarded(path):
        return path
    entries = _manifest_entries()
    where = entries.get(os.path.basename(path))
    if where:
        raise WriteRefused(
            "REFUSING to write %s: it is hashed in %s.\n"
            "A-0124 item 2 forbids changing a hashed file. Write %s instead."
            % (os.path.basename(path), ", ".join(sorted(set(where))),
               os.path.basename(next_letter(path, entries))))
    return path

def open_for_write(path, mode="w", **kw):
    check(path)
    kw.setdefault("encoding", "utf-8")
    if "b" in mode:
        kw.pop("encoding", None)
    return io.open(path, mode, **kw)

def would_refuse(path):
    """For a caller that wants to branch rather than fail."""
    try:
        check(path)
        return None
    except WriteRefused as e:
        return str(e)
