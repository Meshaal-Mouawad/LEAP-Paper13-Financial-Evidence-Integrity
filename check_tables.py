#!/usr/bin/env python3
"""Rebuild the paper's six main and three supplementary tables from saved case rows."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path


def check(label, observed, expected):
    if observed != expected:
        raise ValueError(f"{label}: observed {observed!r}, expected {expected!r}")
    print(f"{label}  {observed}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path, help="directory produced by assemble.py")
    root = p.parse_args().evidence
    exp = root / "experiment"
    finqa = root / "analysis/finqa_validation/results"

    def csv_rows(path):
        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def json_rows(path):
        return json.loads(path.read_bytes())

    rating_batches = (
        ("I", "p4b_batch01/results/ratings_scored.csv", ("plain", "citations", "links"),
         ("correct_final_target", "replay_consistent_final_target", "initial_wrong_repaired",
          "initial_missing_recovered", "initial_correct_preserved", "wrong_target_kept", "abstained")),
        ("II", "p4b_batch02b/results/scored_rows.csv", ("citations", "intact_links", "corrupted_links"),
         ("correct", "replay", "repair", "recovery", "preserved", "false_acceptance", "abstention")),
    )
    for title, path, conditions, keys in rating_batches:
        rows = csv_rows(exp / path)
        check(f"{title} case-condition pairs", len({(r["case_id"], r["condition"]) for r in rows}), 72)
        for condition in conditions:
            group = [r for r in rows if r["condition"] == condition]
            check(f"{title} {condition}", [sum(int(r[k]) for r in group) for k in keys],
                  [24, 24, 3, 9, 12, 0, 0])
            if title == "II":
                check(f"II {condition} full reference-role coverage",
                      sum(int(r["all_recorded_roles_covered"]) for r in group), 24)

    for directory in ("p4b_symbolic_audit", "p4b_batch02b_symbolic"):
        rows = json_rows(exp / directory / "scored_rows.json")
        counts = Counter(r["condition"] for r in rows if r["symbolic_outcome"] == "EQUIVALENT_ON_COMMON_DOMAIN")
        check(f"{directory} equivalent formulas per condition", sorted(counts.values()), [24, 24, 24])

    panels = json_rows(exp / "p4b_batch03_component/scored_rows.json")
    policy_keys = ("numeric_replay_accept", "symbolic_replay_accept", "typed_reference_accept")
    for fault, expected in (("wrong_location", [5, 5, 5]), ("missing_link", [6, 6, 6]),
                            ("equal_number_cross_role", [0, 1, 1]), ("wrong_period", [0, 0, 6]),
                            ("wrong_unit", [0, 0, 6])):
        group = [r for r in panels if r["fault_class"] == fault and r["variant"] == "corrupted"]
        check(f"III {fault} rejections", [sum(not r[k] for r in group) for k in policy_keys], expected)
    check("III intact acceptances", [sum(r[k] for r in panels if r["variant"] == "intact")
                                     for k in policy_keys], [24, 24, 24])

    derived = exp / "p4b_batch03b/amended"
    fits = json_rows(derived / "scored_outputs.json")
    for policy in ("direct", "source_recompute", "typed_refit_intact", "typed_refit_corrupted"):
        group = [r for r in fits if r["policy"] == policy]
        correct = sum(r["final"] is not None and Decimal(r["final"]) == Decimal(r["reference"])
                      for r in group)
        withheld = sum(r["final"] is None for r in group)
        check(f"IV {policy} correct/incorrect/withheld", [correct, len(group) - correct - withheld, withheld],
              [12, 3, 9] if policy == "direct" else [21, 0, 3])

    proposals = json_rows(derived / "proposal_verdicts.json")
    for variant, expected in (("intact", [21, 0, 3]), ("corrupted", [0, 16, 8])):
        counts = Counter(r["verdict"] for r in proposals if r["variant"] == variant)
        check(f"V {variant} accepted/rejected/withheld", [counts[k] for k in ("ACCEPT", "REJECT", "ABSTAIN")], expected)

    decisions = {r["case_id"]: r["verdict"] for r in proposals if r["variant"] == "corrupted"}
    refits = {r["case_id"]: r for r in fits if r["policy"] == "typed_refit_corrupted"}
    check("VI aligned cases", len(set(decisions) & set(refits)), 24)
    pairs = Counter((decisions[k], "WITHHELD" if r["final"] is None else
                     "CORRECT" if Decimal(r["final"]) == Decimal(r["reference"]) else "INCORRECT")
                    for k, r in refits.items())
    for verdict, expected in (("ACCEPT", [0, 0, 0]), ("REJECT", [15, 1, 0]), ("ABSTAIN", [6, 2, 0])):
        check(f"VI {verdict} correct/withheld/incorrect", [pairs[verdict, x] for x in ("CORRECT", "WITHHELD", "INCORRECT")], expected)

    rows = csv_rows(finqa / "finqa_replay_audit.csv")
    for split, expected in (("dev", [883, 883, 883]), ("test", [1147, 1147, 1145])):
        group = [r for r in rows if r["split"] == split]
        check(f"S1 {split} executed/upstream/Decimal",
              [sum(r["status"] == "executed" for r in group), sum(int(r["upstream_reference_agrees"]) for r in group),
               sum(int(r["reference_agrees"]) for r in group)], expected)

    challenge = csv_rows(finqa / "controlled_challenge.csv")
    for key, n in (("reference_answer_agreement", 20), ("reference_answer_plus_arithmetic_replay", 59),
                   ("reference_answer_plus_arithmetic_and_source_bindings", 119)):
        accepted = sum(r[key] == "1" and r["expected_record_valid"] == "1" for r in challenge)
        rejected = sum(r[key] == "0" and r["expected_record_valid"] == "0" for r in challenge)
        check(f"S2 {key} valid accepted/invalid rejected", [accepted, rejected], [41, n])

    operands = csv_rows(exp / "p4b_batch02/scored_rows.csv")
    for key, n in (("numeric", 64), ("locator", 128), ("typed", 258)):
        accepted = sum(r[key] == "True" and r["valid"] == "True" for r in operands)
        rejected = sum(r[key] == "False" and r["valid"] == "False" for r in operands)
        check(f"S3 {key} valid accepted/invalid rejected", [accepted, rejected], [66, n])

    records = csv_rows(root / "analysis/financebench_archive/archived_response_index.csv")
    check("FinanceBench question/configuration pairs", len({(r["financebench_id"], r["configuration_file"])
                                                            for r in records}), 2400)
    check("FinanceBench inherited whole-response labels", dict(Counter(r["original_label"] for r in records)),
          {"Correct Answer": 1135, "Incorrect Answer": 528, "Refusal": 737})


if __name__ == "__main__":
    main()
