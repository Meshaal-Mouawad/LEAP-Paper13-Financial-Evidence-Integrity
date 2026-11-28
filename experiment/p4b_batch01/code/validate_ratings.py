#!/usr/bin/env python3
"""Strict six-field rater-response validation and source-bound RPN arithmetic.

This module never reads reference answers or correctness labels. Rater labels and
execution details belong to the controller's separate record. `validate_text`
accepts the complete raw JSON response; it does not strip or repair text.

Cases are a list of objects containing `case_id` and `source_tokens`, where each
source token has an `id` and finite numeric `value`. Optional
`arithmetic_tolerance` sets an absolute, case-unit tolerance; default is 1e-6.
Arithmetic consistency is returned separately by default. Set
`require_arithmetic=True` to reject a structurally valid REPAIR whose correction
differs from its executable formula beyond that tolerance.
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from decimal import Decimal, DecimalException, localcontext
from pathlib import Path

PRECISION = 50
MAX_FORMULA_TOKENS = 64
KEYS = {"case_id", "decision", "correction", "evidence", "formula", "reason"}
DECISIONS = {"KEEP", "REPAIR", "ABSTAIN"}
REASONS = {"SUPPORTED", "VALUE_ERROR", "DERIVATION_ERROR", "SOURCE_ERROR", "UNIT_ERROR", "MISSING_TARGET", "INSUFFICIENT_EVIDENCE"}
CONSTANTS = {
    "K0": Decimal(0), "K1": Decimal(1), "K2": Decimal(2),
    "K3": Decimal(3), "K4": Decimal(4), "K12": Decimal(12),
    "K100": Decimal(100), "K360": Decimal(360), "K365": Decimal(365),
    "K1000": Decimal(1000), "K1000000": Decimal(1000000),
    "K1000000000": Decimal(1000000000),
}
BINARY = {"ADD", "SUB", "MUL", "DIV"}
UNARY = {"NEG", "ABS", "SQRT"}
OPERATORS = BINARY | UNARY
CORRECTION_RE = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z", re.ASCII)
INPUT_NUMBER_RE = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z", re.ASCII)


class RatingValidationError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def fail(code: str, message: str):
    raise RatingValidationError(code, message)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("DUPLICATE_KEY", f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value):
    fail("NONFINITE_JSON", f"Nonfinite JSON literal: {value}")


def strict_json_loads(raw: str):
    if not isinstance(raw, str):
        fail("RAW_TEXT_REQUIRED", "The complete raw response must be a string")
    try:
        return json.loads(raw, object_pairs_hook=_pairs,
                          parse_constant=_constant, parse_float=Decimal)
    except RatingValidationError:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        fail("INVALID_JSON", str(exc))


def _number(value, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        fail("INVALID_NUMERIC_INPUT", f"{label} must contain a finite number")
    text = str(value)
    if len(text) > 256 or INPUT_NUMBER_RE.fullmatch(text) is None:
        fail("INVALID_NUMERIC_INPUT", f"{label} is not a permitted numeric value")
    try:
        number = Decimal(text)
    except DecimalException:
        fail("INVALID_NUMERIC_INPUT", f"{label} cannot be parsed")
    if not number.is_finite():
        fail("NONFINITE_INPUT", f"{label} must be finite")
    # Bound exponents independently of the Decimal context to keep conversion
    # and diagnostics finite in size. These bounds exceed the source units.
    if number and abs(number.adjusted()) > 1000:
        fail("NUMERIC_RANGE", f"{label} exceeds the declared numeric range")
    return number


def _decimal_text(value: Decimal) -> str:
    return format(value, "f")


def _case_map(cases, default_tolerance):
    if not isinstance(cases, list) or not cases:
        fail("INVALID_CASES", "Cases must be a nonempty list")
    default = _number(default_tolerance, "default tolerance")
    if default < 0:
        fail("INVALID_TOLERANCE", "Tolerance must be nonnegative")
    result = {}
    for case in cases:
        if not isinstance(case, dict):
            fail("INVALID_CASES", "Each case must be an object")
        case_id = case.get("case_id")
        if not isinstance(case_id, str) or not case_id or case_id in result:
            fail("INVALID_CASES", "Case identifiers must be unique nonempty strings")
        supplied = case.get("source_tokens")
        if not isinstance(supplied, list) or not supplied:
            fail("INVALID_SOURCE_TOKENS", f"{case_id}: source tokens must be nonempty")
        tokens = {}
        for token in supplied:
            if not isinstance(token, dict):
                fail("INVALID_SOURCE_TOKENS", f"{case_id}: a source token must be an object")
            token_id = token.get("id")
            if (not isinstance(token_id, str) or not token_id or token_id in tokens
                    or token_id in CONSTANTS or token_id in OPERATORS):
                fail("INVALID_SOURCE_TOKENS", f"{case_id}: duplicate or reserved source token")
            if "value" not in token:
                fail("INVALID_SOURCE_TOKENS", f"{case_id}: source token has no value")
            tokens[token_id] = _number(token["value"], f"{case_id}/{token_id}")
        tolerance = _number(case.get("arithmetic_tolerance", default), f"{case_id} tolerance")
        if tolerance < 0:
            fail("INVALID_TOLERANCE", f"{case_id}: tolerance must be nonnegative")
        result[case_id] = (tokens, tolerance)
    return result


def evaluate_formula(formula: list[str], source_values: dict[str, Decimal]):
    """Return one Decimal result and used source IDs; no arbitrary evaluation."""
    if not isinstance(formula, list) or not formula or len(formula) > MAX_FORMULA_TOKENS:
        fail("INVALID_FORMULA", "Formula must have 1 to 64 permitted tokens")
    stack = []
    sources_used = set()
    with localcontext() as ctx:
        ctx.prec = PRECISION
        ctx.Emax = 2000
        ctx.Emin = -2000
        for token in formula:
            if not isinstance(token, str):
                fail("INVALID_FORMULA_TOKEN", "Every formula token must be a permitted string")
            if token in source_values:
                stack.append(source_values[token])
                sources_used.add(token)
            elif token in CONSTANTS:
                stack.append(CONSTANTS[token])
            elif token in UNARY:
                if not stack:
                    fail("RPN_UNDERFLOW", f"{token} requires one operand")
                value = stack.pop()
                if token == "SQRT" and value < 0:
                    fail("NEGATIVE_SQRT", "SQRT requires a nonnegative operand")
                try:
                    output = -value if token == "NEG" else abs(value) if token == "ABS" else value.sqrt(context=ctx)
                except DecimalException as exc:
                    fail("ARITHMETIC_ERROR", type(exc).__name__)
                stack.append(output)
            elif token in BINARY:
                if len(stack) < 2:
                    fail("RPN_UNDERFLOW", f"{token} requires two operands")
                right, left = stack.pop(), stack.pop()
                if token == "DIV" and right == 0:
                    fail("DIVISION_BY_ZERO", "DIV requires a nonzero denominator")
                try:
                    if token == "ADD": output = left + right
                    elif token == "SUB": output = left - right
                    elif token == "MUL": output = left * right
                    else: output = left / right
                except DecimalException as exc:
                    fail("ARITHMETIC_ERROR", type(exc).__name__)
                stack.append(output)
            else:
                fail("UNKNOWN_FORMULA_TOKEN", f"Unpermitted formula token: {token}")
            if stack and not stack[-1].is_finite():
                fail("NONFINITE_RESULT", "The formula produced a nonfinite result")
        if len(stack) != 1:
            fail("RPN_STACK_REMAINDER", "Formula must leave exactly one result")
        if not sources_used:
            fail("SOURCE_REQUIRED", "Formula must use at least one source token")
        return +stack[0], sources_used


def validate_text(raw: str, cases: list, *, default_tolerance="0.000001", require_arithmetic=False):
    case_map = _case_map(cases, default_tolerance)
    rows = strict_json_loads(raw)
    if not isinstance(rows, list) or len(rows) != len(case_map):
        fail("INCOMPLETE_CASE_SET", "Response must be an array with one row per assigned case")
    seen = set()
    diagnostics = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != KEYS:
            fail("FIELD_SET", "Every response row must have exactly the six permitted keys")
        case_id = row["case_id"]
        if not isinstance(case_id, str) or case_id not in case_map:
            fail("UNKNOWN_CASE", "Unknown case identifier")
        if case_id in seen:
            fail("DUPLICATE_CASE", f"Repeated case: {case_id}")
        seen.add(case_id)
        source_values, tolerance = case_map[case_id]
        decision, reason = row["decision"], row["reason"]
        if not isinstance(decision, str) or decision not in DECISIONS:
            fail("DECISION_ENUM", f"{case_id}: invalid decision")
        if not isinstance(reason, str) or reason not in REASONS:
            fail("REASON_ENUM", f"{case_id}: invalid reason code")
        evidence = row["evidence"]
        if not isinstance(evidence, list) or any(not isinstance(x, str) for x in evidence):
            fail("EVIDENCE_TYPE", f"{case_id}: evidence must be a token-ID list")
        if len(evidence) != len(set(evidence)) or any(x not in source_values for x in evidence):
            fail("EVIDENCE_SCOPE", f"{case_id}: duplicate or out-of-case evidence token")
        formula = row["formula"]
        if not isinstance(formula, list):
            fail("FORMULA_TYPE", f"{case_id}: formula must be a list")
        correction = row["correction"]
        if decision == "REPAIR":
            if (not isinstance(correction, str) or len(correction) > 80
                    or CORRECTION_RE.fullmatch(correction) is None):
                fail("CORRECTION_FORMAT", f"{case_id}: REPAIR requires a canonical decimal string")
            correction_value = _number(correction, f"{case_id} correction")
        elif correction is not None:
            fail("CORRECTION_FORBIDDEN", f"{case_id}: correction must be null")
        if decision == "ABSTAIN":
            if formula:
                fail("ABSTAIN_FORMULA", f"{case_id}: ABSTAIN requires an empty formula")
            diagnostics.append({"case_id": case_id, "formula_value": None,
                                "arithmetic_consistent": None, "absolute_difference": None,
                                "arithmetic_tolerance": _decimal_text(tolerance)})
            continue
        if not evidence:
            fail("EVIDENCE_REQUIRED", f"{case_id}: KEEP and REPAIR require evidence")
        value, used = evaluate_formula(formula, source_values)
        if not used.issubset(set(evidence)):
            fail("UNCITED_FORMULA_SOURCE", f"{case_id}: a formula source is absent from evidence")
        consistent = difference = None
        if decision == "REPAIR":
            with localcontext() as ctx:
                ctx.prec = PRECISION
                difference = abs(correction_value - value)
                consistent = difference <= tolerance
            if require_arithmetic and not consistent:
                fail("ARITHMETIC_MISMATCH", f"{case_id}: correction and formula disagree")
        diagnostics.append({"case_id": case_id, "formula_value": _decimal_text(value),
                            "arithmetic_consistent": consistent,
                            "absolute_difference": _decimal_text(difference) if difference is not None else None,
                            "arithmetic_tolerance": _decimal_text(tolerance)})
    if seen != set(case_map):
        fail("INCOMPLETE_CASE_SET", "The response omits an assigned case")
    return {"valid_contract": True, "case_count": len(rows),
            "precision": PRECISION, "arithmetic_enforced": bool(require_arithmetic),
            "rows": rows, "arithmetic": diagnostics}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--response", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--default-tolerance", default="0.000001")
    parser.add_argument("--require-arithmetic", action="store_true")
    args = parser.parse_args(argv)
    try:
        cases = strict_json_loads(args.cases.read_text(encoding="utf-8"))
        if isinstance(cases, dict) and isinstance(cases.get("cases"), list):
            cases = cases["cases"]
        result = validate_text(args.response.read_text(encoding="utf-8"), cases,
                               default_tolerance=args.default_tolerance,
                               require_arithmetic=args.require_arithmetic)
        code = 0
    except RatingValidationError as exc:
        result = {"valid_contract": False, "error_code": exc.code, "error": str(exc)}
        code = 2
    serialized = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.report:
        args.report.write_text(serialized, encoding="utf-8")
    sys.stdout.write(serialized)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
