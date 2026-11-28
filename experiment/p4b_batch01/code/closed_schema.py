"""Per-case JSON schema companion to the authoritative raw-text validator.

Use validate_ratings.validate_text on the complete original response. JSON schema
alone cannot detect duplicate JSON keys after parsing or replay the arithmetic.
Cases contain source_tokens as objects with id and value fields.
"""
import validate_ratings as contract


def build_schema(cases):
    case_map = contract._case_map(cases, "0.000001")
    alternatives = []
    for case_id, (values, _) in case_map.items():
        sources = list(values)
        alternatives.append({
            "type": "object",
            "additionalProperties": False,
            "required": sorted(contract.KEYS),
            "properties": {
                "case_id": {"const": case_id},
                "decision": {"enum": sorted(contract.DECISIONS)},
                "correction": {"anyOf": [{"type": "null"}, {"type": "string", "pattern": "^-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?$", "maxLength": 80}]},
                "evidence": {"type": "array", "items": {"enum": sources}, "uniqueItems": True, "maxItems": len(sources)},
                "formula": {"type": "array", "items": {"enum": sources + list(contract.CONSTANTS) + sorted(contract.OPERATORS)}, "maxItems": contract.MAX_FORMULA_TOKENS},
                "reason": {"enum": sorted(contract.REASONS)},
            },
            "allOf": [
                {"if": {"properties": {"decision": {"const": "REPAIR"}}},
                 "then": {"properties": {"correction": {"type": "string", "pattern": "^-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?$"}}},
                 "else": {"properties": {"correction": {"type": "null"}}}},
                {"if": {"properties": {"decision": {"const": "ABSTAIN"}}},
                 "then": {"properties": {"formula": {"maxItems": 0}}},
                 "else": {"properties": {"evidence": {"minItems": 1}, "formula": {"minItems": 1}}}},
            ],
        })
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "array", "minItems": len(cases), "maxItems": len(cases), "items": {"oneOf": alternatives}}
