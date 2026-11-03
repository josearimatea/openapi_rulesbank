# tests/unit/test_diagnostic.py

"""
Unit tests for the diagnostic report — no external deps.

A rejected rule exists only in this report, so it has to keep the whole rule and the
whole reason, and tell apart rules that share a type, a source name and a field.
"""

import json

from openapi_rulesbank.utils import diagnostic
from openapi_rulesbank.utils.diagnostic import DiagnosticCollector

LONG = "x" * 500


def _rule(value: str = "application/json", text: str = "body") -> dict:
    return {
        "section_id": "184", "rule_type": "request_body", "source_name": "changeMOIs",
        "rule_text": text,
        "openapi_mapping": {"openapi_object": "paths./a.patch.requestBody",
                            "openapi_field": "content", "openapi_value": value},
        "reflector_score": 0.1, "reflection_reasoning": LONG, "reflection_flagged": True,
        "reflection_rag_context": LONG,
    }


def _error(rule: dict, error_type: str = "discard") -> dict:
    return {"error_type": error_type, "stage": "semantic", "section_id": "184",
            "rule": rule, "instruction": LONG}


def _record(collector, reflected, errors, validated) -> list[dict]:
    collector.record_iteration(
        iteration_num=1, reflected_rules=reflected, validation_errors=errors,
        validated_rules=validated, section_feedback=[], reflector_section_reflection=[],
        validator_section_reflection=[], error_rate=0.0,
    )
    return collector.iterations[-1]["rules"]


def test_nothing_is_cut():
    rule = _rule(text=LONG)
    got = _record(DiagnosticCollector(), [rule], [_error(rule)], [])[0]
    assert got["rule_text"] == LONG
    assert got["openapi_mapping"] == rule["openapi_mapping"]
    assert got["reflector"]["reasoning"] == LONG
    assert got["reflector"]["rag_context"] == LONG
    assert got["validator"]["instruction"] == LONG


def test_media_types_of_one_body_do_not_mix():
    merge, patch = _rule("application/merge-patch+json"), _rule("application/json-patch+json")
    got = _record(DiagnosticCollector(), [merge, patch], [_error(patch)], [merge])
    assert got[0]["validator"]["passed"] is True
    assert got[1]["validator"]["passed"] is False
    assert got[1]["validator"]["error_type"] == "discard"


def test_identical_copies_each_keep_their_verdict():
    one, two = _rule(), _rule()
    got = _record(DiagnosticCollector(), [one, two], [_error(two)], [one])
    assert sorted(r["validator"]["passed"] for r in got) == [False, True]


def test_a_skipped_rule_is_not_reported_as_passed():
    got = _record(DiagnosticCollector(), [_rule()], [], [])[0]
    assert got["validator"]["passed"] is False
    assert got["validator"]["skipped"] is True


def test_save_keeps_one_file_and_rewrites_it(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostic, "diagnostic_dir_for", lambda _: str(tmp_path))
    collector = DiagnosticCollector()
    rule = _rule()
    _record(collector, [rule], [_error(rule)], [])
    first = collector.save("doc", "ProvMnS")
    _record(collector, [rule], [], [rule])
    assert collector.save("doc", "ProvMnS") == first
    assert len(list(tmp_path.iterdir())) == 1
    with open(first, encoding="utf-8") as f:
        assert len(json.load(f)["iterations"]) == 2


def test_builder_imports_the_collector():
    # The old import inside builder_node pointed at a module that does not exist,
    # so turning the diagnostic mode on would stop the run at the last section.
    from openapi_rulesbank.nodes import builder
    assert hasattr(builder, "_diagnostic")
