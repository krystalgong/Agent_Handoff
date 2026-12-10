# Reproducing the Stage-2 analysis

Start with [the results index](../reports/stage2/README.md). Reports, plot data,
PNG previews and vector exports are committed so findings can be reviewed without
running models. No experiment data was removed or regenerated during packaging.

## Review inputs and provenance

The authoritative 69-case E decisions are in
`work/analysis/baseline_validity/single_review/review_sheet.csv`. That CSV is
intentionally versioned despite the general `work/` ignore rule. These are
Andrew's single-analyst, assisted reviews. Mirrored P1/P2/P3 answers do not
constitute independent reviewers or evidence of inter-annotator agreement.

The D working CSV at
`work/analysis/edit_validity/single_review/review_sheet.csv` is also retained.
Its `assessed` status records provisional audit findings, not human adjudication.
Original experiment annotations, generated notes and execution results retain
their original meanings; audits and overlays are separate derived artifacts.

`jsons/` contains local supplied annotation inputs and is ignored. Generated
packets, drafts, caches and other scratch work remain ignored; they are not
required to compute results from the authoritative review CSVs and recorded runs.
The older pilot and interval charts remain as evidence/backup views, not current
primary estimates. CSV attributes preserve exact bytes for source fingerprints.

## Offline analysis order

Run from the repository root, with the existing recorded data present:

```bash
python -m handoff.baseline_validity --root .
python -m handoff.baseline_review --root .
python -m handoff.checker_audit --root .
python -m handoff.fact_audit --root .
python -m handoff.edit_audit --root .
python -m handoff.outcome_audit --root .
python -m handoff.paired_audit --root .
python -m handoff.paired_outcomes --root .
python -m handoff.u_diagnostic_audit --root .
python -m handoff.u_receiver_audit --root .
python -m handoff.full_history_diagnostic --root .
```

Plot/report builders require Matplotlib (and its NumPy dependency):

```bash
python -m handoff.analysis_report --root .
python -m handoff.presentation_figures --root .
python -m handoff.format_timing --root .
python -m handoff.cost_drivers --root .
```

The existing plotting interpreter is
`/fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python`.
Set `MPLCONFIGDIR` to a writable directory under `/tmp` when needed.
Each report documents its exact population, measurements, limitations and hashes.
These commands perform offline analysis, not LLM experiments. The review tools
preserve existing final E decisions; do not delete the authoritative CSV before
regenerating review packets. Original A-failure continuation coverage remains
incomplete; none of these commands creates missing experiments.

## Tests

The new analysis tests use standard-library `unittest`. Run them individually
with `python -m unittest discover -s tests -p test_<module>.py`.
The pre-existing `tests/test_stage2.py` uses pytest and the Tau2 environment; it
cannot be collected by the available default Python without those dependencies.
A successful analysis-only test run is not a claim that the original experimental
pipeline integration suite has passed.
