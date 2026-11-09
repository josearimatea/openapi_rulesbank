# tests/unit/test_builder_force_include.py

"""
The Builder at a section's last attempt (Problems N.26) — no external deps.

- a rule the Validator asked to correct, never corrected, enters marked
  validation_passed=False;
- a rule the Validator DISCARDED never enters;
- the identity used to skip an already validated rule is the full one: two media
  types of one body are two rules;
- the missing rules never created are written to metadata.unresolved_missing.
"""

import json

from openapi_rulesbank.config.settings import MAX_ITERATIONS
from openapi_rulesbank.nodes.builder import builder_node


def _rule(media: str, text: str) -> dict:
    return {"section_id": "1", "section_title": "1 Resource", "rule_type": "request_body",
            "source_name": "body", "rule_text": text,
            "openapi_mapping": {"openapi_object": "paths./x.patch",
                                "openapi_field": "requestBody.content",
                                "openapi_value": media},
            "reflector_score": 0.9, "reflection_reasoning": "", "reflection_flagged": False}


def _error(rule: dict, error_type: str) -> dict:
    return {"stage": "semantic", "error_type": error_type, "section_id": "1",
            "rule": rule, "instruction": f"{error_type} it"}


def _run(tmp_path, errors, validated=(), unresolved=()):
    out = tmp_path / "bank.json"
    state = {
        "main_doc_path": "spec.md", "final_output_path": str(out),
        "section_iteration_count": MAX_ITERATIONS, "current_section_idx": 0,
        "extraction_plan": {"sections_to_extract": [{"section_id": "1"}]},
        "parsed_sections": [{"section_id": "1", "title": "1 Resource", "content": ""}],
        "validated_rules": [dict(r, validation_passed=True) for r in validated],
        "validation_errors": errors, "unresolved_missing": list(unresolved),
    }
    builder_node(state)
    return json.loads(out.read_text(encoding="utf-8"))


def test_a_discard_is_not_force_included(tmp_path):
    bank = _run(tmp_path, [_error(_rule("application/json", "discarded"), "discard")])
    assert [r["rule_text"] for r in bank["rules"]] == []


def test_an_uncorrected_rule_is_force_included_as_not_validated(tmp_path):
    bank = _run(tmp_path, [_error(_rule("application/json", "uncorrected"), "correction")])
    assert [(r["rule_text"], r["validation_passed"]) for r in bank["rules"]] == \
        [("uncorrected", False)]


def test_another_media_type_of_a_validated_body_is_still_force_included(tmp_path):
    validated = [_rule("application/json", "json body")]
    errors = [_error(_rule("application/merge-patch+json", "merge body"), "correction")]
    bank = _run(tmp_path, errors, validated=validated)
    assert sorted(r["rule_text"] for r in bank["rules"]) == ["json body", "merge body"]


def test_missing_rules_never_created_reach_the_metadata(tmp_path):
    entry = {"section_id": "1", "section_title": "1 Resource",
             "request": "Add the 204 response", "origin": "asked_not_created"}
    bank = _run(tmp_path, [], unresolved=[entry])
    assert bank["metadata"]["unresolved_missing"] == [entry]
