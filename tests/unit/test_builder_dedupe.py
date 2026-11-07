# tests/unit/test_builder_dedupe.py

"""
Unit tests for the Builder's last deduplication — no external deps.

Two rules on the same address: the validated one stays, in the place of the first.
"""

from openapi_rulesbank.nodes.builder import _dedupe_rules


def _rule(value: str, passed: bool) -> dict:
    return {"section_id": "1", "rule_type": "schema_property", "source_name": "x",
            "rule_text": value,
            "openapi_mapping": {"openapi_object": "components/schemas/A",
                                "openapi_field": "properties.x", "openapi_value": "string"},
            "validation_passed": passed}


def test_a_validated_rule_replaces_a_forced_one_in_its_place():
    other = {**_rule("other", True),
             "openapi_mapping": {"openapi_object": "components/schemas/B",
                                 "openapi_field": "properties.y", "openapi_value": "string"}}
    kept = _dedupe_rules([_rule("forced", False), other, _rule("validated", True)])
    assert [r["rule_text"] for r in kept] == ["validated", "other"]


def test_among_validated_rules_the_first_stays():
    kept = _dedupe_rules([_rule("first", True), _rule("second", True)])
    assert [r["rule_text"] for r in kept] == ["first"]


def test_a_forced_rule_never_replaces_a_validated_one():
    kept = _dedupe_rules([_rule("validated", True), _rule("forced", False)])
    assert [r["rule_text"] for r in kept] == ["validated"]
