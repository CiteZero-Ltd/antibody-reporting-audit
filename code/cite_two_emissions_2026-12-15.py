# -*- coding: utf-8 -*-
"""A-0191 item 3: emit the two of ours that the citation pass found with no register row.

Row 6, the 306 files in the frozen manifest, counted from the manifest.
Row 214, the 111 papers of the Key Resources Table comparison, recomputed from the KRT split.
The script refuses unless each count closes against the file it came from.
Written into 00_CONTROL, which is where 19 of the register's 21 deliverables live.
"""
import csv, hashlib, importlib.util, io, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
GUARD = load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
REG = load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
ROOT = os.path.dirname(HERE)
MAN = os.path.join(HERE, "SHA256SUMS_2026-12-03.txt")
KRT = os.path.join(ROOT, "11_manual_check", "validation", "scoring", "krt_split_2026-12-04.csv")
sha = lambda p: hashlib.sha256(io.open(p, "rb").read()).hexdigest()

# --- the manifest: count its entries, and make the arithmetic close against the file ---
lines = io.open(MAN, encoding="utf-8", errors="replace").read().split("\n")
nonblank = [l for l in lines if l.strip()]
entries = [l for l in nonblank if re.match(r"^[0-9a-f]{64}\s", l.strip())]
comments = [l for l in nonblank if l.lstrip().startswith("#")]
paths = [l.strip().split(None, 1)[1] for l in entries]
if len(entries) + len(comments) != len(nonblank):
    sys.exit("REFUSED: %d entries plus %d comments do not account for %d non-blank lines"
             % (len(entries), len(comments), len(nonblank)))
if len(set(paths)) != len(paths):
    sys.exit("REFUSED: the manifest lists a path twice")
N_FILES = len(entries)

# --- the KRT comparison: the three groups that have a KRT or a STAR section ---
krt = list(csv.DictReader(io.open(KRT, encoding="utf-8-sig", errors="replace")))
by = {r["group"]: int(r["n_papers"]) for r in krt}
NEED = ("KRT with STAR", "KRT without STAR", "STAR without KRT", "neither")
if set(by) != set(NEED):
    sys.exit("REFUSED: the KRT split has groups %s" % sorted(by))
N_KRT = by["KRT with STAR"] + by["KRT without STAR"] + by["STAR without KRT"]
SMALLEST = min(by["KRT with STAR"], by["KRT without STAR"], by["STAR without KRT"])
if N_KRT + by["neither"] != 1190:
    sys.exit("REFUSED: the four groups sum to %d, not the 1,190 papers the measure runs on"
             % (N_KRT + by["neither"]))

print("manifest: %d sha256 entries, %d comment lines, %d non-blank" % (N_FILES, len(comments), len(nonblank)))
print("KRT: %d + %d + %d = %d papers with a table or a STAR section; 'neither' holds %d; total %d"
      % (by["KRT with STAR"], by["KRT without STAR"], by["STAR without KRT"], N_KRT,
         by["neither"], N_KRT + by["neither"]))
print("smallest contrast group: %d" % SMALLEST)

OUT = os.path.join(HERE, "results_citation_two_numbers_2026-12-15.txt")
if os.path.exists(OUT):
    sys.exit("REFUSED: the deliverable exists")
with GUARD.open_for_write(OUT, "w", encoding="utf-8") as f:
    REG.set_deliverable(OUT)
    f.write("The two figures the citation pass found printed with no register row (A-0191 item 3)\n\n")
    REG.emit(N_FILES, "citation2:frozen_manifest_files", source_file=MAN,
             selector="lines matching a 64-character sha256 followed by a path",
             transform="integer",
             source_recipe="counted in this run; %d entries plus %d comment lines account for all "
                           "%d non-blank lines" % (N_FILES, len(comments), len(nonblank)))
    f.write("frozen manifest, files listed            %d\n" % N_FILES)
    REG.emit(N_KRT, "citation2:krt_comparison_papers", source_file=KRT,
             selector="n_papers summed over the three groups that have a key-resources table or a "
                      "STAR methods section",
             transform="integer",
             source_recipe="recomputed in this run as %d + %d + %d; with 'neither' at %d the four "
                           "groups sum to the 1,190 papers the measure runs on"
                           % (by["KRT with STAR"], by["KRT without STAR"],
                              by["STAR without KRT"], by["neither"]))
    f.write("Key Resources Table comparison, papers    %d\n" % N_KRT)
    REG.emit(SMALLEST, "citation2:krt_smallest_contrast", source_file=KRT,
             selector="the smallest n_papers among the three groups with a table or a STAR section",
             transform="integer",
             source_recipe="read in this run; it is the 'STAR without KRT' group and it is the "
                           "'one contrast on four' the limitation names")
    f.write("smallest contrast group, papers           %d\n" % SMALLEST)
print("\ndeliverable %s" % os.path.basename(OUT))
print("manifest sha256 %s" % sha(MAN)[:20])
print("krt sha256      %s" % sha(KRT)[:20])
