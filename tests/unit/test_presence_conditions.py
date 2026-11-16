# tests/unit/test_presence_conditions.py

"""
Presence conditions found in other clauses reach every stage that writes or judges
"required" — no LLM calls.

A type's table marks an attribute M, but another clause of the spec may make it
absent (run 09/nov: PatchItem.value, absent for "remove" per the stage 2 text that
names it nodeValue; Scope.scopeLevel, absent with BASE_ONLY/BASE_ALL per the
ScopeType enumeration). The type section never saw those clauses and both required
lists came out wrong, with the Reflector dismissing the stage 2 text (Problems N.8).
Phase 1 now writes presence_queries; the code runs them and the hits travel in the
section's verdict.
"""

from openapi_rulesbank.prompts.rule_type_definitions import RULE_TYPE_DEFINITIONS
from openapi_rulesbank.prompts.section_analyzer_prompts import (
    SectionImports,
    section_import_ref_prompt,
)
from openapi_rulesbank.utils.parsers import format_section_verdict


def test_phase1_can_ask_presence_queries():
    out = SectionImports(presence_queries=[{"attribute": "a", "query": "a shall be absent"}])
    assert out.presence_queries[0].attribute == "a"
    assert "presence_queries" in section_import_ref_prompt.messages[0].prompt.template


def test_the_verdict_carries_the_conditions_to_the_reviewers():
    verdict = {"section_kind": "type_definition", "emits_schema_properties": True,
               "presence_conditions": "PRESENCE CONDITIONS — the attribute shall be absent"}
    assert "PRESENCE CONDITIONS" in format_section_verdict(verdict)


def test_no_conditions_no_block():
    verdict = {"section_kind": "type_definition", "emits_schema_properties": True}
    assert "PRESENCE CONDITIONS" not in format_section_verdict(verdict)


def test_the_required_rule_counts_a_condition_from_another_clause():
    rule = RULE_TYPE_DEFINITIONS["schema_property"]
    assert "counts exactly like one in the section's own text" in rule
    assert "PRESENCE CONDITIONS" in rule
