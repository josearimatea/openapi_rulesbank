# tests/unit/test_pending_refs.py

"""
Unit tests for rules with a pending $ref target — no external deps.

The rule is created and judged in its own section; the section that settles the type
completes its $ref. Nothing may be lost on the way: not a media type, not a type of a
rule that waits for two, not the reason a completion was refused.
"""

from openapi_rulesbank.nodes.extractor import _expected_completion
from openapi_rulesbank.utils.pending_refs import (
    apply_to_bank,
    latest_form,
    mark_awaiting,
    pending_key,
    register_awaiting,
)


def _body(value: str, types: list[str]) -> dict:
    return {
        "section_id": "174", "section_title": "HTTP PATCH", "rule_type": "request_body",
        "source_name": "modifyMOIAttributes", "rule_text": "body",
        "openapi_mapping": {"openapi_object": "paths./a.patch.requestBody",
                            "openapi_field": "content", "openapi_value": value,
                            "references": [{"file": "", "schema_name": t} for t in types]},
        "validation_notes": "",
    }


def _complete(memory: dict, rule: dict, type_name: str, file: str, section: str) -> dict:
    """What the Extractor and the Validator do when a section settles a type."""
    done = _expected_completion(latest_form(memory, pending_key(rule), rule), type_name, file)
    before = {t for e in memory.values() for w in e.get("awaiting_completion", [])
              if w["key"] == pending_key(rule) for t in w.get("completed_types", [])}
    updates: dict = {}
    mark_awaiting(memory, updates, pending_key(rule), [type_name], completed_in=section,
                  completed_mapping={k: done["openapi_mapping"][k]
                                     for k in ("openapi_value", "references")},
                  completed_types=sorted(before | {type_name}))
    return {**memory, **updates}


def test_media_types_of_one_body_wait_apart():
    merge = _body("application/merge-patch+json", ["Resource"])
    patch = _body("application/json-patch+json", ["Resource"])
    updates: dict = {}
    register_awaiting({}, updates, merge, ["Resource"])
    register_awaiting({}, updates, patch, ["Resource"])
    assert pending_key(merge) != pending_key(patch)
    assert len(updates["Resource"]["awaiting_completion"]) == 2


def test_registering_twice_keeps_one_entry():
    rule = _body("application/json", ["Resource"])
    updates: dict = {}
    register_awaiting({}, updates, rule, ["Resource"])
    register_awaiting(updates, updates, rule, ["Resource"])
    assert len(updates["Resource"]["awaiting_completion"]) == 1


def test_an_accepted_completion_reaches_the_bank_and_nothing_else_changes():
    rule = _body("application/json", ["Filter"])
    updates: dict = {}
    register_awaiting({}, updates, rule, ["Filter"])
    memory = _complete(updates, rule, "Filter", "TS28623_ComDefs.yaml", "184")
    out, never = apply_to_bank([rule], memory, finished=True)
    assert out[0]["openapi_mapping"]["references"] == \
        [{"file": "TS28623_ComDefs.yaml", "schema_name": "Filter"}]
    assert out[0]["openapi_mapping"]["openapi_value"] == "application/json"
    assert out[0]["section_id"] == "174" and out[0]["rule_text"] == "body"
    assert never == []
    assert rule["openapi_mapping"]["references"][0]["file"] == ""  # state rule untouched


def test_a_rule_waiting_for_two_types_keeps_both_completions():
    rule = _body("oneOf [$ref: '#/components/schemas/Resource', "
                 "$ref: '#/components/schemas/PatchItem']", ["Resource", "PatchItem"])
    updates: dict = {}
    register_awaiting({}, updates, rule, ["Resource", "PatchItem"])
    memory = _complete(updates, rule, "Resource", "", "184")
    memory = _complete(memory, rule, "PatchItem", "X.yaml", "194")
    out, _ = apply_to_bank([rule], memory, finished=True)
    value = out[0]["openapi_mapping"]["openapi_value"]
    assert "'#/components/schemas/Resource'" in value
    assert "X.yaml#/components/schemas/PatchItem" in value


def test_a_refused_completion_leaves_the_rule_with_the_reason():
    rule = _body("application/json", ["NotificationType"])
    updates: dict = {}
    register_awaiting({}, updates, rule, ["NotificationType"])
    mark_awaiting(updates, updates, pending_key(rule), ["NotificationType"],
                  completion_failed_in="180", failure_reason="a field, not a type")
    out, never = apply_to_bank([rule], updates, finished=False)
    assert out[0]["openapi_mapping"] == rule["openapi_mapping"]
    assert "a field, not a type" in out[0]["validation_notes"]
    assert never[0]["section_id"] == "174"


def test_a_type_never_settled_is_noted_only_at_the_end():
    rule = _body("application/json", ["ErrorResponseDefault"])
    updates: dict = {}
    register_awaiting({}, updates, rule, ["ErrorResponseDefault"])
    out, never = apply_to_bank([rule], updates, finished=False)
    assert out[0]["validation_notes"] == "" and never == []
    out, never = apply_to_bank([rule], updates, finished=True)
    assert "no section stated" in out[0]["validation_notes"]
    assert len(never) == 1
