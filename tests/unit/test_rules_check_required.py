# tests/unit/test_rules_check_required.py

"""
Unit tests for the 'required' list of a schema — no external deps.

A table cell read into the list ("n/a") is not a property name and is rejected.
"""

from openapi_rulesbank.utils.rules_check import check_mapping_for_type


def _required(value: str) -> list[str]:
    return check_mapping_for_type("schema_property", {
        "openapi_object": "components/schemas/Resource",
        "openapi_field": "required", "openapi_value": value})


def test_property_names_pass():
    assert _required("[id, attributes]") == []
    assert _required("['op', 'path']") == []


def test_a_cell_value_is_rejected():
    errors = _required("[id, attributes, n/a]")
    assert len(errors) == 1 and "n/a" in errors[0]
