# -*- coding: utf-8 -*-
"""A-0227 item 3: build repo_release/ as an exact mirror of the repository at release.

Paths resolve from the deposit root; nothing outside the deposit is read or written (A-0230 item 1).
Every figure in the README is counted here, never typed (A-0104).
"""
import csv, hashlib, io, os, re, shutil
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DEPOSIT = os.path.dirname(HERE) if os.path.basename(HERE) == "code" else HERE
CODE, DATA = os.path.join(DEPOSIT, "code"), os.path.join(DEPOSIT, "data")
REL = os.path.join(DEPOSIT, "repo_release")
REPO = "https://github.com/CiteZero-Ltd/antibody-reporting-audit"
TAG = "v1.0.0"


def sha(p):
    return hashlib.sha256(io.open(p, "rb").read()).hexdigest()


def commercial_sentence():
    """The commercial-licence wording, taken from code/README.md, not retyped."""
    t = io.open(os.path.join(CODE, "README.md"), encoding="utf-8").read()
    m = re.search(r"(Commercial licen[cs]es[^\n]*?\.)", t)
    if not m:
        raise SystemExit("REFUSED: code/README.md has no commercial-licence sentence to quote")
    return m.group(1).strip()


def count_corpus():
    f = os.path.join(DATA, "antibodies_with_reagent_class_2026-12-17.csv")
    pri = set()
    with io.open(f, encoding="utf-8-sig") as g:
        rows = list(csv.DictReader(g))
    print("   reagent_class values:", dict(Counter(r.get("reagent_class", "") for r in rows)))
    print("   role values:", dict(Counter(r.get("role", "") for r in rows)))
    for r in rows:
        if r.get("role") == "primary" and r.get("reagent_class") == "antibody":
            pri.add(r["paper_id"])
    # second gate: at least one protocol carrying a scorable step
    with io.open(os.path.join(DATA, "steps.csv"), encoding="utf-8-sig") as g:
        srows = list(csv.DictReader(g))
    print("   step outcome values:", dict(Counter(r.get("outcome", "") for r in srows)))
    scorable = {r["paper_id"] for r in srows if r.get("outcome") in ("0", "1", "2")}
    both = pri & scorable
    print("   primary-antibody gate %d | scorable-step gate %d | both %d"
          % (len(pri), len(scorable), len(both)))
    pap = os.path.join(DATA, "papers_analysis_2026-09-29.csv")
    with io.open(pap, encoding="utf-8-sig") as g:
        n_pap = len(list(csv.DictReader(g)))
    return len(both), n_pap, len(rows)


def main():
    os.makedirs(REL, exist_ok=True)
    # 1. code/
    dst = os.path.join(REL, "code")
    os.makedirs(dst, exist_ok=True)
    n_code = 0
    for f in sorted(os.listdir(CODE)):
        s = os.path.join(CODE, f)
        if os.path.isfile(s):
            d = os.path.join(dst, f)
            if not os.path.exists(d) or sha(s) != sha(d):
                shutil.copy2(s, d)
            n_code += 1

    # 2. root LICENSE: the three-point header, then the canonical AGPL text unaltered
    agpl_src = os.path.join(CODE, "LICENSE")
    agpl = io.open(agpl_src, encoding="utf-8").read()
    comm = commercial_sentence()
    header = (
        "CiteZero antibody-reporting audit: what is licensed, and how\n"
        "=============================================================\n\n"
        "1. The code in this repository is licensed AGPL-3.0. The full text follows below.\n\n"
        "2. The data in the Zenodo record are CC BY 4.0, with one exception: sentences quoted\n"
        "   from the source articles keep each article's own licence. Those licences are listed\n"
        "   per paper in the data archive (paper_licences_2026-12-18b.csv).\n\n"
        "3. %s\n\n" % comm +
        "The canonical AGPL-3.0 text below was fetched from https://www.gnu.org/licenses/"
        "agpl-3.0.txt\non 2026-12-18 and is reproduced unaltered; its SHA-256 is\n%s.\n\n"
        % sha(agpl_src) +
        "-" * 78 + "\n\n")
    lic = os.path.join(REL, "LICENSE")
    with io.open(lic, "w", encoding="utf-8", newline="\n") as f:
        f.write(header + agpl)
    if agpl not in io.open(lic, encoding="utf-8").read():
        raise SystemExit("REFUSED: the AGPL text was altered when writing the root LICENSE")

    # 3. CITATION.cff with license-url pointing at the root LICENSE at the tag
    cff = io.open(os.path.join(DEPOSIT, "CITATION.cff"), encoding="utf-8").read()
    url = "%s/blob/%s/LICENSE" % (REPO, TAG)
    if "license-url:" in cff:
        cff = re.sub(r"^license-url:.*$", 'license-url: "%s"' % url, cff, flags=re.M)
    else:
        cff = re.sub(r"^(repository-code:.*)$", r'\1\nlicense-url: "%s"' % url, cff, flags=re.M)
    with io.open(os.path.join(REL, "CITATION.cff"), "w", encoding="utf-8", newline="\n") as f:
        f.write(cff)
    if not re.search(r'^date-released: 9999-01-01\s*$', cff, flags=re.M):
        raise SystemExit("REFUSED: date-released is no longer the loud placeholder A-0226 requires")

    # 4. root README.md, every figure counted above
    n_pri, n_pap, n_ab = count_corpus()
    n_data = sum(len(fs) for _r, _d, fs in os.walk(DATA))
    readme = """# Antibody-reporting audit: analysis code

Analysis code for an audit of how completely antibody-staining methods are reported in papers in
cancer biology, immunology and neuroscience.

The article reports the findings. This repository holds the code; the data are deposited at Zenodo
and the two are cited together in `CITATION.cff`.

## What is here

- `code/` - {n_code} files: the analysis scripts as they were run, their libraries, a pinned
  `requirements.txt`, and `README.md` describing each script.

Each script is byte-identical to the file that produced the numbers it is credited with, so its
SHA-256 can be checked against the manifests in the data archive. They were not rewritten for
release, which is why they resolve their inputs from a fixed directory layout rather than from
arguments.

## Running them

The scripts expect the project's own directory layout. `code/make_run_tree.py`, run from the Zenodo
data archive, reconstructs that layout inside the archive from the archive's own files and writes
`run_tree/run.sh`, which runs a script with every path resolving inside the archive. See
`code/README.md`. Not every script can run from the archive alone: some read the manuscript text,
which is not deposited, and `run_tree/RUNNABILITY_2026-12-19.csv` records, for each script, whether
it ran, refused, or stopped on an input the archive does not carry.

## The corpus, in numbers

- {n_pap:,} papers in the analysis file.
- {n_pri:,} papers contribute to the completeness measures: those with at least one primary antibody
  and at least one protocol carrying a scorable step.
- {n_ab:,} reagent rows, classified by role and reagent class.
- {n_data} files in the data archive.

## Licence

The code is AGPL-3.0; the full text is in `LICENSE`, which also states what covers the data.
{comm}

## Citation

See `CITATION.cff`. Please cite the article, not this repository alone.
""".format(n_code=n_code, n_pap=n_pap, n_pri=n_pri, n_ab=n_ab, n_data=n_data, comm=comm)
    with io.open(os.path.join(REL, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)

    # 5. the manifest of the release, for the tag check
    rows = []
    for root, _d, files in os.walk(REL):
        for f in sorted(files):
            if f in ("RELEASE_SHA256SUMS.txt", "PUSH.md"):
                continue   # process files, not release content; excluded from the push
            p = os.path.join(root, f)
            rows.append((sha(p), os.path.relpath(p, REL).replace(os.sep, "/")))
    rows.sort(key=lambda r: r[1])
    with io.open(os.path.join(REL, "RELEASE_SHA256SUMS.txt"), "w", encoding="utf-8",
                 newline="\n") as f:
        for h, r in rows:
            f.write("%s  %s\n" % (h, r))
    print("\nrepo_release/: %d files (%d in code/)" % (len(rows) + 1, n_code))
    print("   root LICENSE  %s" % sha(lic)[:16])
    print("   README.md     %s" % sha(os.path.join(REL, "README.md"))[:16])
    print("   CITATION.cff  %s" % sha(os.path.join(REL, "CITATION.cff"))[:16])
    print("   license-url -> %s" % url)


if __name__ == "__main__":
    main()
