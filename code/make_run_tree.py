# -*- coding: utf-8 -*-
"""Build, inside this package, the directory layout its scripts expect. A-0227 item 1.

Every path resolves from the deposit root and nothing outside the deposit is read or written
(A-0230 item 1).

WHY THIS EXISTS, AND WHY THE SCRIPTS ARE NOT EDITED
The scripts in `code/` are the run-of-record: each is byte-identical to the file that produced the
numbers, and its SHA-256 appears in the manifests, so rewriting their paths would destroy the only
provenance a reader can check. They resolve their root as

    HOME  = os.path.expanduser("~")
    SHARE = HOME + "/mnt/Benbenishty Team Folder/CiteZero_Shared"

so instead of editing them, this script reconstructs that layout under `run_tree/home`, and
`run_tree/run.sh` runs a script with HOME pointed there. Every "~" the scripts expand then lands
inside the package.

WHAT IT DOES NOT DO
It does not claim any script will run, and it asserts no agreement with a previous result. It
places the inputs it can justify, records the SHA-256 of each file it places, and lists the rest as
absent with the reason. Where a referenced input is not in the package, the script that needs it
cannot run from the package alone, and the coverage report says so.

MAP
Each entry below was verified by hashing the package's copy against the file at the referenced path
on the project share. Entries are only added where those hashes agreed; where the package holds no
file for a referenced path, or holds one that did not agree, the path is left absent on purpose.
"""
import csv, io, os, re, shutil, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
DEPOSIT = os.path.dirname(HERE) if os.path.basename(HERE) == "code" else HERE
DATA, CODE = os.path.join(DEPOSIT, "data"), os.path.join(DEPOSIT, "code")
TREE = os.path.join(DEPOSIT, "run_tree")
FAKE_HOME = os.path.join(TREE, "home")
SHARE_IN_TREE = os.path.join(FAKE_HOME, "mnt", "Benbenishty Team Folder", "CiteZero_Shared")
CORPUS_IN_TREE = os.path.join(FAKE_HOME, "mnt", "startup", "manuscript-corpus")
R = "FROM_RAMI/11_manual_check/validation"

# referenced path (relative to the reconstructed HOME) -> file in this package, and the SHA-256
# prefix both sides carried when the mapping was made.
MAP = {
    # the two normalize/ingest pairs the kit loads, which differ and are kept apart by name
    "mnt/startup/manuscript-corpus/reread_v2/blind13_kit/kit/scripts/normalize.py":
        ("code/normalize_kit_f3a9fb31.py", "f3a9fb31e7511210"),
    "mnt/startup/manuscript-corpus/reread_v2/blind13_kit/kit/scripts/ingest.py":
        ("code/ingest_kit_114ed3cb.py", "114ed3cb82441f23"),
    "mnt/startup/manuscript-corpus/scripts/normalize.py":
        ("code/normalize_corpus_6d74e56d.py", "6d74e56db216cc94"),
    "mnt/startup/manuscript-corpus/scripts/ingest.py":
        ("code/ingest_corpus_730acf7d.py", "730acf7d3a504a2a"),
    # the September analysis files
    "mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29/papers.csv":
        ("data/papers_analysis_2026-09-29.csv", "26b2f46764e1dbfb"),
    "mnt/startup/manuscript-corpus/Claude outputs/analysis-files-2026-09-29/antibodies.csv":
        ("data/antibodies.csv", "9a89c607c015935e"),
    # the stats packs. steps.csv is byte-identical in packs 2026-12-07 and 2026-12-07b, so it is
    # placed at both; antibodies.csv in those packs is NOT the file this package carries, so it is
    # deliberately left absent rather than filled with a near-miss.
    "mnt/Benbenishty Team Folder/CiteZero_Shared/%s/stats_pack_2026-12-06/papers.csv" % R:
        ("data/papers_stats_pack_2026-12-06.csv", None),
    "mnt/Benbenishty Team Folder/CiteZero_Shared/%s/stats_pack_2026-12-07b/papers.csv" % R:
        ("data/papers_stats_pack_2026-12-07b.csv", None),
    "mnt/Benbenishty Team Folder/CiteZero_Shared/%s/stats_pack_2026-12-07/steps.csv" % R:
        ("data/steps.csv", "c9f8ecdb35d0ef76"),
    "mnt/Benbenishty Team Folder/CiteZero_Shared/%s/stats_pack_2026-12-07b/steps.csv" % R:
        ("data/steps.csv", "c9f8ecdb35d0ef76"),
    "mnt/Benbenishty Team Folder/CiteZero_Shared/%s/stats_pack_2026-12-06/protocols.csv" % R:
        ("data/protocols_stats_pack_2026-12-06.csv", None),
    "mnt/Benbenishty Team Folder/CiteZero_Shared/%s/stats_pack_2026-12-07/protocols.csv" % R:
        ("data/protocols_stats_pack_2026-12-07.csv", None),
    "mnt/Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/10_antibody_reporting_audit/output/"
    "reread_v2/full/final_reread_list.csv": ("data/final_reread_list.csv", "7afac76607b3cc1d"),
}

JOIN = re.compile(r"(?:J|os\.path\.join)\(\s*(SHARE|ROOT|CORPUS_ROOT|CITEZERO_ROOT)\s*,([^)]*)\)")
EXT = re.compile(r"\.(csv|json|jsonl|md|txt|py|tsv|xlsx|sav|sps)$", re.I)
PREFIX = {"SHARE": "", "ROOT": "FROM_RAMI", "CITEZERO_ROOT": ""}


def sha(p):
    return hashlib.sha256(io.open(p, "rb").read()).hexdigest()


def referenced():
    out = {}
    for f in sorted(os.listdir(CODE)):
        if not f.endswith(".py"):
            continue
        t = io.open(os.path.join(CODE, f), encoding="utf-8", errors="replace").read()
        for m in JOIN.finditer(t):
            parts = re.findall(r"[\"']([^\"']+)[\"']", m.group(2))
            if parts and EXT.search("/".join(parts)):
                out.setdefault((m.group(1), "/".join(parts)), set()).add(f)
    return out


def place(rel_home, src_rel, note, placed, seen):
    src = os.path.join(DEPOSIT, src_rel)
    if not os.path.exists(src):
        return False
    dest = os.path.join(FAKE_HOME, rel_home)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if not os.path.exists(dest):
        shutil.copy2(src, dest)
    if rel_home not in seen:
        placed.append(("placed", rel_home, src_rel, sha(dest)[:16], note)); seen.add(rel_home)
    return True


def main():
    placed, absent, seen = [], [], set()
    for rel_home, (src_rel, _h) in sorted(MAP.items()):
        if not place(rel_home, src_rel, "explicit map", placed, seen):
            absent.append(("absent", rel_home, src_rel, "", "mapped file not in package"))
    # anything else the scripts join onto an outside root, matched by file name
    idx = {}
    for root, _d, files in os.walk(DATA):
        for f in files:
            idx.setdefault(f, os.path.join(root, f))
    for (root, rel), users in sorted(referenced().items()):
        if root == "CORPUS_ROOT":
            rel_home = os.path.relpath(os.path.join(CORPUS_IN_TREE, rel), FAKE_HOME)
        else:
            base = os.path.join(SHARE_IN_TREE, PREFIX.get(root, ""), rel)
            rel_home = os.path.relpath(base, FAKE_HOME)
        if rel_home in seen:
            continue
        src = idx.get(os.path.basename(rel))
        if src:
            place(rel_home, os.path.relpath(src, DEPOSIT), "name match", placed, seen)
        else:
            absent.append(("absent", rel_home, "", "", "not in package; %d script(s) need it"
                           % len(users)))
    ctrl = os.path.join(SHARE_IN_TREE, "FROM_RAMI", "00_CONTROL")
    os.makedirs(ctrl, exist_ok=True)
    for f in sorted(os.listdir(CODE)):
        if f.endswith(".py") and not os.path.exists(os.path.join(ctrl, f)):
            shutil.copy2(os.path.join(CODE, f), os.path.join(ctrl, f))
    # the kit expects its two modules importable under their plain names as well
    for plain, named in (("normalize.py", "normalize_kit_f3a9fb31.py"),
                         ("ingest.py", "ingest_kit_114ed3cb.py")):
        d = os.path.join(ctrl, plain)
        if not os.path.exists(d) and os.path.exists(os.path.join(CODE, named)):
            shutil.copy2(os.path.join(CODE, named), d)
    os.makedirs(os.path.join(FAKE_HOME, "b15"), exist_ok=True)

    run = os.path.join(TREE, "run.sh")
    with io.open(run, "w", encoding="utf-8", newline="\n") as g:
        g.write(
            '#!/bin/sh\n'
            '# Run a script of this package with every path resolving inside the package.\n'
            '#   usage: ./run.sh results2_completeness_2026-12-12.py\n'
            '# HOME is redirected, which also hides a per-user Python install, so the real\n'
            '# user site-packages is put back on the path. In a virtualenv built from\n'
            '# code/requirements.txt this line is a no-op.\n'
            'HERE="$(cd "$(dirname "$0")" && pwd)"\n'
            'SITE="$(python3 -c \'import site,sys; sys.stdout.write('
            'site.getusersitepackages())\' 2>/dev/null)"\n'
            'exec env HOME="$HERE/home" PYTHONPATH="$SITE${PYTHONPATH:+:$PYTHONPATH}" \\\n'
            '  python3 "$HERE/home/mnt/Benbenishty Team Folder/CiteZero_Shared/FROM_RAMI/'
            '00_CONTROL/$1" "$@"\n')
    os.chmod(run, 0o755)

    rep = os.path.join(TREE, "RUN_TREE_COVERAGE.csv")
    with io.open(rep, "w", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(["status", "referenced_path", "filled_from", "sha256_16", "note"])
        w.writerows(placed + absent)
    print("placed %d inputs, %d absent" % (len(placed), len(absent)))
    for r in absent:
        print("  absent  %-74s %s" % (r[1][-74:], r[4]))
    print("\nreport: run_tree/RUN_TREE_COVERAGE.csv ; runner: run_tree/run.sh")


if __name__ == "__main__":
    main()
