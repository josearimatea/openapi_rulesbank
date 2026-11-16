# tests/unit/test_path_level_parameter.py

"""
The Validator is shown the same parameter already at the path level — no LLM.

OpenAPI 3.0.1, Path Item Object: path-level parameters apply to every operation of
the path and may be overridden there. In the run of 09/nov the DELETE (section 168)
repeated className and id, already at /{className}={id} (section 162), and both
passed: the duplicate check looks at the same address only (Problems N.35). The
code now FINDS the path-level counterpart; the Validator decides copy or override.
"""

from openapi_rulesbank.utils.parsers import path_level_counterpart


def _rule(sid, obj, field, value="string", rule_type="path_parameter"):
    return {"section_id": sid, "rule_type": rule_type,
            "openapi_mapping": {"openapi_object": obj, "openapi_field": field,
                                "openapi_value": value}}


PATH_CLASS = _rule("162", "paths./{className}={id}", "parameters[in=path,name=className]")
PATH_ID = _rule("162", "paths./{className}={id}", "parameters[in=path,name=id]")
VALIDATED = [PATH_CLASS, PATH_ID]


def test_an_operation_parameter_finds_its_path_level_twin():
    op = _rule("168", "paths./{className}={id}.delete", "parameters[in=path,name=className]")
    assert path_level_counterpart(op, VALIDATED) == [PATH_CLASS]


def test_a_different_name_or_location_finds_nothing():
    other = _rule("164", "paths./{className}={id}.get", "parameters[in=query,name=scope]")
    assert path_level_counterpart(other, VALIDATED) == []


def test_another_path_finds_nothing():
    other = _rule("9", "paths./other.delete", "parameters[in=path,name=className]")
    assert path_level_counterpart(other, VALIDATED) == []


def test_a_path_level_rule_is_never_its_own_twin():
    assert path_level_counterpart(PATH_CLASS, VALIDATED) == []


def test_a_rule_that_is_no_parameter_finds_nothing():
    resp = _rule("168", "paths./{className}={id}.delete", "default", rule_type="response")
    assert path_level_counterpart(resp, VALIDATED) == []
