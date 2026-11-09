# tests/unit/test_duplicate_check.py

"""
A discard for duplication stands only when the copy exists (Problems N.24) — no
external deps. In the run of 07/nov the 204 of the notifyMOIChanges callback was
discarded as a duplicate of itself.
"""

from openapi_rulesbank.nodes.validator import find_duplicate

OBJ = "paths./x.put.callbacks.notifyMOIChanges.{$request.body#/notificationRecipientAddress}.post"


def _rule(obj: str, field: str, value: str) -> dict:
    return {"section_id": "1", "rule_type": "response", "source_name": "204",
            "openapi_mapping": {"openapi_object": obj, "openapi_field": field,
                                "openapi_value": value}}


def test_the_rule_is_not_its_own_copy():
    rule = _rule(OBJ, "responses.204", "No Content")
    cited = {"openapi_object": OBJ, "openapi_field": "responses.204", "openapi_value": ""}
    assert find_duplicate(cited, rule, [rule]) is None


def test_a_rule_at_the_cited_address_is_a_copy():
    rule = _rule(OBJ, "responses.204", "No Content")
    other = _rule(OBJ, "responses.204", "No Content")
    cited = {"openapi_object": OBJ, "openapi_field": "responses.204"}
    assert find_duplicate(cited, rule, [rule, other]) is other


def test_another_callback_is_not_a_copy():
    rule = _rule(OBJ, "responses.204", "No Content")
    other = _rule(OBJ.replace("notifyMOIChanges", "notifyMOICreation"), "responses.204", "")
    cited = {"openapi_object": OBJ, "openapi_field": "responses.204"}
    assert find_duplicate(cited, rule, [rule, other]) is None


def test_the_value_tells_media_types_apart():
    rule = _rule("paths./x.patch", "requestBody.content", "application/json-patch+json")
    other = _rule("paths./x.patch", "requestBody.content", "application/merge-patch+json")
    cited = {"openapi_object": "paths./x.patch", "openapi_field": "requestBody.content",
             "openapi_value": "application/json-patch+json"}
    assert find_duplicate(cited, rule, [rule, other]) is None
    cited["openapi_value"] = "application/merge-patch+json"
    assert find_duplicate(cited, rule, [rule, other]) is other
