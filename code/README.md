# Code: what runs, in what order

Every script here produces at least one number the paper prints. The list is taken from the number register's `producing_script` column, so it cannot drift from what the paper reports.

## The order, from frozen inputs to the register

The stages below are derived from what each script actually reads, not asserted. A script appears in the earliest stage whose inputs it reads.

### 1. Frozen inputs

The three extraction snapshots, deposited separately under the data doi.

- `a0214_pmc10579373_check_2026-12-17.py`
- `autoantibody_final_table_2026-12-17.py`
- `b11_two_identification_measures_2026-12-14.py`
- `deposit_snapshot_reconcile_2026-12-17.py`

### 2. Analysis files

The tables built from the snapshots by the ingest and normalise steps.

- `b12_supplementary_unread_sensitivity_2026-12-14.py`
- `b15_emit_2026-12-14.py`
- `b15_emit_september_basis_2026-12-14b.py`
- `b15_fix_fully_reproducible_2026-12-14c.py`
- `build_completeness_rules_sentence_2026-12-10e.py`
- `deposit_antibodies_reagent_class_2026-12-17.py`
- `flow_cytometry_weighted_emit_2026-12-16.py`
- `immunology_weight_share_2026-12-15.py`
- `methods_figures_2026-12-14.py`
- `results1_corpus_2026-12-12.py`
- `supplement_s16_2026-12-17.py`
- `supplement_s1_2026-12-17.py`
- `supplement_s8_2026-12-17.py`
- `title_intervals_2026-12-17.py`

### 3. Scoring

The weighted measures and their bootstrap intervals.

- `results2_completeness_2026-12-12.py`
- `results2_steps_and_antibody_2026-12-12.py`
- `results3_distribution_2026-12-13.py`
- `results4_crosstab_kit_2026-12-17.py`
- `results6_technique_2026-12-13.py`
- `results7_steps_2026-12-13.py`
- `section10_robustness_emit_2026-12-17.py`

### 4. Validation and re-read

The blind comparison, the planted-error audit, the hand-checks and the re-read.

- `handcheck_emit_and_withdraw_2026-12-14.py`
- `results11_step_emit_2026-12-15.py`
- `results11_validation_2026-12-14.py`
- `results12_reread_emit_2026-12-17.py`
- `results12_strata_emit_2026-12-17.py`
- `supplement_s12_s13_2026-12-17.py`
- `useofai_emit_2026-12-17.py`

### 5. Models

The variance partition and the journal-requirement models, including the spss output.

- `section8_remove_and_reemit_2026-12-15.py`
- `section9_emit_2026-12-15.py`
- `supplement_s9_2026-12-17.py`
- `wald_f_emit_2026-12-14b.py`

### 6. Later stages and assembly

Scripts that build on the outputs above, or that read a written deliverable rather than a data file: supplement tables, the title checks, the deposit itself.

- `cite_two_emissions_2026-12-15.py`
- `krt_composition_2026-12-15.py`
- `provenance_reemit_2026-12-16.py`
- `register_fixes_2026-12-17.py`
- `screening_stages_emit_2026-12-16.py`
- `supplement_fixes_2026-12-17.py`
- `supplement_s10_s7_2026-12-17.py`
- `supplement_s14_2026-12-17.py`
- `supplement_s6_2026-12-17.py`
- `supplement_sm1_fix_2026-12-17.py`
- `title_check_a0208_2026-12-17.py`
- `versions_emit_2026-12-14.py`

## How to reproduce a number

Start from the register, not from a script. Each row of `data/numbers_register_2026-12-12.csv` gives the number as printed, where it appears, the file it came from, the selector within that file, the transformation applied and the script that emitted it. Find the row, open the source file it names, apply the selector, and the script in this folder shows the arithmetic.

Read `../README.md` first: it records several traps in the data that will otherwise cost you an afternoon, including a field that is not a boolean and filenames that occur more than once with different contents.

## A limitation of this folder

A small number of printed figures were emitted from an interactive session rather than from a script file, and so have no script here. They are named in `../README.md`. Every other printed number has its script in this folder.

## Licence

This code is licensed AGPL-3.0; the full text is in `LICENSE`. Commercial licences for use outside the terms of the AGPL are available from CiteZero Ltd (amit@citezero.org).

## Versions

The analysis ran under these versions. `requirements.txt` pins the Python packages that the code in
this folder imports.

| Component | Version |
|---|---|
| Python | 3.10.12 |
| numpy | 2.2.6 |
| scipy | 1.15.3 |
| pandas | 2.3.3 |
| statsmodels | 0.15.0 |
| R | 4.3.3 |
| R: lme4 | 1.1.35.1 |
| R: ordinal | 2023.12.4 |
| SPSS | 31 |

R with lme4 and ordinal is needed only for the variance partition reported in Table S9; SPSS only
for the Section 8 models and the independent check in Table S14. Everything else runs under Python.

## Which manifest governs

`CODE_MANIFEST_2026-12-19.csv` is the current manifest of this folder and governs.
`CODE_MANIFEST_2026-12-17.csv` is kept unchanged beside it because its hash is recorded elsewhere;
it predates the modules added on 19 December and is superseded.

`IMPORT_AUDIT_2026-12-19.csv` lists every import of every script here and where each resolves:
the standard library, a package pinned in `requirements.txt`, or a file in this folder. The two
`normalize` and two `ingest` modules carry a hash in their names because the analysis loads two
different versions of each, one from the frozen scoring kit and one from the corpus tree; the
run tree built by `make_run_tree.py` places each at the path its caller expects.

## The 25 rows that were emitted interactively

Twenty-five rows of the number register name `<stdin>` as their producing script: they were emitted
from an interactive session, so no file records how they were made. They are:

- `autoab:serum_counted`
- `sensb15:all_protocols_complete_september_balanced_supp_read_only`
- `sensb15:all_protocols_complete_september_balanced_supp_read_only_ci_high`
- `sensb15:all_protocols_complete_september_balanced_supp_read_only_ci_low`
- `sensb15:all_protocols_complete_september_cancer_supp_read_only`
- `sensb15:all_protocols_complete_september_cancer_supp_read_only_ci_high`
- `sensb15:all_protocols_complete_september_cancer_supp_read_only_ci_low`
- `sensb15:all_protocols_complete_september_immunology_supp_read_only`
- `sensb15:all_protocols_complete_september_immunology_supp_read_only_ci_high`
- `sensb15:all_protocols_complete_september_immunology_supp_read_only_ci_low`
- `sensb15:all_protocols_complete_september_neuroscience_supp_read_only`
- `sensb15:all_protocols_complete_september_neuroscience_supp_read_only_ci_high`
- `sensb15:all_protocols_complete_september_neuroscience_supp_read_only_ci_low`
- `sensb15:fully_reproducible_september_balanced_supp_read_only`
- `sensb15:fully_reproducible_september_balanced_supp_read_only_ci_high`
- `sensb15:fully_reproducible_september_balanced_supp_read_only_ci_low`
- `sensb15:fully_reproducible_september_cancer_supp_read_only`
- `sensb15:fully_reproducible_september_cancer_supp_read_only_ci_high`
- `sensb15:fully_reproducible_september_cancer_supp_read_only_ci_low`
- `sensb15:fully_reproducible_september_immunology_supp_read_only`
- `sensb15:fully_reproducible_september_immunology_supp_read_only_ci_high`
- `sensb15:fully_reproducible_september_immunology_supp_read_only_ci_low`
- `sensb15:fully_reproducible_september_neuroscience_supp_read_only`
- `sensb15:fully_reproducible_september_neuroscience_supp_read_only_ci_high`
- `sensb15:fully_reproducible_september_neuroscience_supp_read_only_ci_low`

`code/reconstruct_stdin_rows_2026-12-19b.py` recomputes them from the sources the rows themselves
name, and writes `code/stdin_rows_comparison_2026-12-19b.csv`, which lists for each row the register
value, the recomputed value and the difference. It asserts no agreement; the differences are there to
be read.

Twenty-four of the twenty-five are recomputed. The twenty-fifth, `autoab:serum_counted`, cannot be
recomputed from this package: its source is `snapshots/2026-09-26-final/immunology/papers.jsonl`,
which the package excludes.

An earlier attempt, `reconstruct_stdin_rows_2026-12-19.py` with
`stdin_rows_comparison_2026-12-19.csv`, is **superseded and should not be used**. It read the
completeness flags straight from the stats pack, which is the scoring before the B15 buffer rules,
where these rows are on the scoring after them. Both files are kept so the error is visible rather
than hidden.
