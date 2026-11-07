# tests/unit/test_validated_elsewhere.py

"""
Unit tests for what the missing-rule stages see of other sections — no external deps.

A rule another section validated on the same path or schema exists: it must be shown,
so it is never asked for again as missing (Problems N.23).
"""

from openapi_rulesbank.utils.parsers import format_section_verdict, validated_elsewhere


def _rule(section: str, obj: str, field: str) -> dict:
    return {"section_id": section, "rule_type": "x", "source_name": "s", "rule_text": "t",
            "openapi_mapping": {"openapi_object": obj, "openapi_field": field,
                                "openapi_value": "v"}}


PATH_PARAM = _rule("147", "paths./{className}={id}", "parameters[in=path,name=id]")
GET_QUERY = _rule("150", "paths./{className}={id}.get", "parameters[in=query,name=scope]")
OTHER_PATH = _rule("200", "paths./other", "get")
SCHEMA = _rule("188", "components/schemas/Resource", "properties.id")


def test_a_path_level_rule_is_shown_to_an_operation_of_that_path():
    patch_body = _rule("176", "paths./{className}={id}.patch.requestBody", "content")
    got = validated_elsewhere([patch_body], [PATH_PARAM, GET_QUERY, OTHER_PATH, SCHEMA], "176")
    assert PATH_PARAM in got and GET_QUERY in got
    assert OTHER_PATH not in got and SCHEMA not in got


def test_a_schema_rule_is_shown_for_the_same_schema_only():
    req = _rule("190", "components/schemas/Resource", "required")
    assert validated_elsewhere([req], [SCHEMA, PATH_PARAM], "190") == [SCHEMA]


def test_the_section_own_rules_are_not_shown_again():
    own = _rule("176", "paths./{className}={id}.patch", "patch")
    assert validated_elsewhere([own], [own], "176") == []


def test_the_skip_list_reaches_the_verdict():
    text = format_section_verdict({"skip_rules": "  - query_parameter scope on GET"})
    assert "query_parameter scope on GET" in text and "NEVER missing" in text
    assert "NEVER missing" not in format_section_verdict({"skip_rules": "None."})
