# Numerical recovery and evidence integrity in AI-generated financial answers

This is the analysis code for a study of financial question answering. It evaluates numerical recovery, the formula that produced the answer, and the disposition of the source bindings supplied with that answer. A companion data package contains frozen ratings, case-level outcomes, protocols and provenance. Each original analysis file has one storage location. The assembly program recreates paths shared by multiple historical batches.

## Reproduce the published tables offline

Place the two extracted directories alongside one another. Run these commands from the code directory using Python 3.12. The offline check uses the Python standard library.

```bash
python assemble.py --data ../Harvard_Dataverse --out ../review-evidence
python check_tables.py ../review-evidence
python replay.py ../review-evidence --joint-only
```

The first command verifies 164 original file hashes. The second recomputes the six main and three supplementary tables from recorded rows. The third reruns the case join from the separately scored inputs. The two input packages are read-only throughout.

## Replay the analysis from pinned benchmark releases

Use a new output directory for each assembly. The full replay was tested with Python 3.12.14 and SymPy 1.14.0. Assembly retrieves the 20 URLs recorded under `kind=upstream` in the companion `REPLAY_MAP.json`, then verifies each file against its frozen SHA-256 digest. It reconstructs the original fields and regenerates the source-bearing packets. Review the publisher terms listed in the data package before retrieval.

```bash
python -m pip install -r requirements.txt
python assemble.py --data ../Harvard_Dataverse --out ../full-evidence --fetch
python replay.py ../full-evidence
```

For offline full replay from an existing copy, replace `--fetch` with `--upstream /path/to/benchmark-root`. That root must contain the `data/finqa` and `data/financebench` paths listed in `REPLAY_MAP.json`. This local-input route was used to verify the package. The online and local routes share the same file-identity checks.

Full assembly restores and verifies all 205 original replay paths. Ten analysis groups run in fresh temporary directories and compare 35 substantive outputs against the frozen evidence. CSV comparisons check ordered cells and JSON comparisons check parsed values. The FinQA summary's execution timestamp is excluded from the value comparison. Historical rater judgments enter as recorded inputs. The analysis makes zero new model calls. Original reference-preparation scripts retain the historical paths required for their code hashes. The replay starts from the recovered, frozen reference registers.

## Entry points

| Program | Purpose |
| --- | --- |
| `assemble.py` | Verify and assemble the code, companion data and optional upstream inputs |
| `check_tables.py` | Recompute tables I–VI and S1–S3 from case records |
| `replay.py` | Verify benchmark replay, rating scores, symbolic comparisons, component checks, refits and joint dispositions |
| `analysis/` | Frozen FinQA and FinanceBench analysis programs |
| `experiment/` | Frozen packet, contract, scoring, symbolic and source-fit programs |

The study-specific source is supplied for research review. The author controls any subsequent software-license grant. Upstream benchmark and software terms are recorded in the data package.

## Manuscript submission record

**Title:** Numerical recovery and evidence integrity in AI-generated financial answers

**Journal:** International Journal of Accounting Information Systems (Elsevier)

**Submitted:** November 29, 2026

**Submitted version:** v1.9-r4

**Article type:** Full Length Article

**Derived research data:** https://doi.org/10.7910/DVN/RC1FGV

The original computational research commit referenced in the submitted manuscript is:

`5d71d7ff123ec6f5b2ffcddf1bf3e136c5571f2b`

Private submission documents and research archives are retained separately from the public repository.

## November 2026 reproducibility update

See [v2.0-r15 figure and analysis release](releases/v2.0-r15-jcae/README.md).
