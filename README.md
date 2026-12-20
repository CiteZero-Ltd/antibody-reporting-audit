# Antibody-reporting audit: analysis code

Analysis code for an audit of how completely antibody-staining methods are reported in papers in
cancer biology, immunology and neuroscience.

The article reports the findings. This repository holds the code; the data are deposited at Zenodo
and the two are cited together in `CITATION.cff`.

## What is here

- `code/` - 98 files: the analysis scripts as they were run, their libraries, a pinned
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

- 1,358 papers in the analysis file.
- 1,190 papers contribute to the completeness measures: those with at least one primary antibody
  and at least one protocol carrying a scorable step.
- 24,794 reagent rows, classified by role and reagent class.
- 228 files in the data archive.

## Licence

The code is AGPL-3.0; the full text is in `LICENSE`, which also states what covers the data.
Commercial licences for use outside the terms of the AGPL are available from CiteZero Ltd (amit@citezero.

## Citation

See `CITATION.cff`. Please cite the article, not this repository alone.
