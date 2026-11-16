# tests/unit/test_user_context.py

"""
The user's errata reaches every layer that decides a rule, apart from the legacy
YAML — no LLM calls.

helper_context holds ONLY the errata (--aux), which outranks the section text;
legacy_yaml_context holds the previous-release YAML (--legacy-yaml), which ranks
below it (prompts/user_context.py). Until 13/nov/2026 both rode in one block, the
pre-analysis Phase 1 and Phase 3 and the $ref completion checks never saw the
errata, and Phase 1 recorded the origin of an errata-given type as "not stated"
(Problems N.7).
"""

from openapi_rulesbank.nodes.reader import reader_node
from openapi_rulesbank.prompts.extractor_prompts import extractor_prompt
from openapi_rulesbank.prompts.planner_prompts import planner_prompt
from openapi_rulesbank.prompts.ref_completion_check_prompts import (
    ref_completion_reflector_prompt,
    ref_completion_validator_prompt,
)
from openapi_rulesbank.prompts.reflector_prompts import (
    reflector_prompt,
    reflector_section_prompt,
)
from openapi_rulesbank.prompts.section_analyzer_prompts import (
    section_analyzer_prompt,
    section_import_ref_prompt,
    section_scope_prompt,
)
from openapi_rulesbank.prompts.validator_prompts import (
    validator_prompt,
    validator_reflector_review_prompt,
    validator_section_init_prompt,
)

# Calls that received the errata before and also carry the legacy YAML.
WITH_LEGACY = {
    "planner": planner_prompt,
    "phase2": section_analyzer_prompt,
    "extractor": extractor_prompt,
    "reflector_rule": reflector_prompt,
    "reflector_section": reflector_section_prompt,
    "validator_init": validator_section_init_prompt,
    "validator_rule": validator_prompt,
    "validator_review": validator_reflector_review_prompt,
}
# Calls that decide by the spec and now get the errata alone.
ERRATA_ONLY = {
    "phase1": section_import_ref_prompt,
    "phase3": section_scope_prompt,
    "ref_completion_reflector": ref_completion_reflector_prompt,
    "ref_completion_validator": ref_completion_validator_prompt,
}


def test_every_deciding_call_receives_the_errata():
    for name, prompt in {**WITH_LEGACY, **ERRATA_ONLY}.items():
        assert "helper_context" in prompt.input_variables, name


def test_the_legacy_yaml_has_its_own_variable():
    for name, prompt in WITH_LEGACY.items():
        assert "legacy_yaml_context" in prompt.input_variables, name
    for name, prompt in ERRATA_ONLY.items():
        assert "legacy_yaml_context" not in prompt.input_variables, name


def test_the_errata_block_states_the_precedence():
    text = extractor_prompt.format_messages(
        **{v: "x" for v in extractor_prompt.input_variables})[-1].content
    assert "USER ERRATA" in text and "LEGACY YAML" in text
    assert "(1) this errata; (2) the text of the specification" in text


def test_phase1_reads_the_origin_from_the_errata():
    system = section_import_ref_prompt.messages[0].prompt.template
    assert "CHECK 3b" in system


def test_the_reader_keeps_errata_and_legacy_yaml_apart(tmp_path):
    doc = tmp_path / "spec.md"
    doc.write_text("# 1 Scope\n\nText.\n\n# 2 Resource\n\nThe resource.\n", encoding="utf-8")
    errata = tmp_path / "errata.md"
    errata.write_text("ERRATA LINE", encoding="utf-8")
    legacy = tmp_path / "old.yaml"
    legacy.write_text("openapi: 3.0.1\nLEGACY LINE\n", encoding="utf-8")

    out = reader_node({
        "main_doc_path": str(doc),
        "auxiliary_doc_paths": [str(errata)],
        "legacy_yaml_path": str(legacy),
        "target_yaml": "X",
    })

    assert out["helper_context"] == "ERRATA LINE"
    assert "LEGACY LINE" in out["legacy_yaml_context"]
    assert "LEGACY" not in out["helper_context"]
