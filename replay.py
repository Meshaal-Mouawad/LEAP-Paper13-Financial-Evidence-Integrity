#!/usr/bin/env python3
"""Rerun deterministic analyses in disposable copies and compare their outputs."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


# Each group starts from the verified evidence. Receipts that record the time
# of the current run are intentionally separate from substantive outputs.
GROUPS = [
    ("FinQA reference and constructed challenge", "analysis/finqa_validation",
     ["code/run_batch.py", "code/verify_batch.py"],
     ["results/RESULTS.json", "results/finqa_replay_audit.csv", "results/controlled_challenge.csv",
      "results/operand_bindings.json", "results/controlled_sources.json", "results/controlled_cases.json"]),
    ("FinanceBench archive", "analysis", ["audit_financebench_archive.py"],
     ["financebench_archive/summary.json", "financebench_archive/archived_response_index.csv",
      "financebench_archive/configuration_counts.csv", "financebench_archive/discrepancies.json"]),
    ("First matched ratings", "experiment/p4b_batch01", ["code/analyze_ratings.py"],
     ["results/ratings_scored.csv", "results/RESULTS.json", "results/paired_case_outcomes.csv"]),
    ("Second matched ratings", "experiment/p4b_batch02b", ["code/score_confirmed.py"],
     ["results/scored_rows.csv", "results/paired.csv", "results/RESULTS.json"]),
    ("First symbolic replay", "experiment/p4b_symbolic_audit", ["run.py"],
     ["scored_rows.json", "results.json"]),
    ("Second symbolic replay", "experiment/p4b_batch02b_symbolic", ["run.py"],
     ["scored_rows.json", "results.json"]),
    ("Constructed operand records", "experiment/p4b_batch02", ["run.py"],
     ["scored_rows.csv", "scored_rows.json", "results.json"]),
    ("Proposal panels", "experiment/p4b_batch03_component", ["run.py", "check.py"],
     ["scored_rows.csv", "scored_rows.json", "results.json", "verification.json"]),
    ("Source-derived fits and amended decisions", "experiment/p4b_batch03b",
     ["fit.py", "score.py", "score_v11.py", "check.py"],
     ["fits.json", "results.json", "amended/scored_outputs.json", "amended/proposal_verdicts.json",
      "amended/results.json", "verification_receipt.json"]),
    ("Joint case table", "experiment/p4b_batch04", ["run.py"], ["joined_cases.csv", "RESULTS.json"]),
]


def load_output(path):
    if path.suffix == ".json":
        obj = json.loads(path.read_bytes())
        if path.parts[-4:] == ("analysis", "finqa_validation", "results", "RESULTS.json"):
            del obj["executed_utc"]
        return obj
    if path.suffix == ".csv":
        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.reader(f))
    return path.read_bytes()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path, help="output from assemble.py")
    p.add_argument("--joint-only", action="store_true", help="run the offline joint-case check")
    args = p.parse_args()
    original = args.evidence.resolve()
    for label, folder, scripts, outputs in GROUPS[-1:] if args.joint_only else GROUPS:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            shutil.copytree(original, work)
            for script in scripts:
                cmd = [sys.executable, str(work / folder / script)]
                if script == "code/run_batch.py":
                    cmd.extend(["--data", str(work / "data/finqa"), "--root", str(work / folder)])
                proc = subprocess.run(cmd, cwd=work, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT)
                if proc.returncode:
                    raise SystemExit(f"{label} failed in {script}:\n{proc.stdout}")
            for name in outputs:
                old = original / folder / name
                new = work / folder / name
                if load_output(new) != load_output(old):
                    raise SystemExit(f"{label}: changed output in {name}")
        print(f"PASS  {label} ({len(outputs)} output comparisons)", flush=True)


if __name__ == "__main__":
    main()
