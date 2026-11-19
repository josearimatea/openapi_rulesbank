"""What is already owned is decided by address, not by the LLM (Problems N.40a).

Cases from the runs: 207 lost NotifyMoiDeletion.correlatedNotifications (16/nov) to a
skip judged from NotifyMoiCreation's; 189 re-emitted GET 200 that 164 already had
(18/nov); the PATCH request body has four media types at one object and field.
The same criterion run offline over the banks of 09, 16 and 18/nov skipped no rule
of the final banks except that GET 200 duplicate
(data/outputs/diagnostic/skip_by_address_20261118.log).
"""

from openapi_rulesbank.prompts.section_analyzer_prompts import CandidateRule
from openapi_rulesbank.utils.parsers import media_types_of, skip_by_address

GET_200 = ("application/json: $ref: '#/components/schemas/Resource'; "
           "application/vnd.3gpp.object-tree-hierarchical+json: $ref: "
           "'#/components/schemas/Resource'; application/vnd.3gpp.object-tree-flat+json: "
           "array of $ref: '#/components/schemas/Resource'")


def _rule(section, rule_type, obj, field, value="x"):
    return {"section_id": section, "rule_type": rule_type,
            "openapi_mapping": {"openapi_object": obj, "openapi_field": field,
                                "openapi_value": value}}


def _cand(rule_type, obj, field, media=()):
    return CandidateRule(text="t", rule_type=rule_type, openapi_object=obj,
                         openapi_field=field, media_types=list(media))


VALIDATED = [
    _rule("206", "schema_property", "components/schemas/NotifyMoiCreation",
          "properties.correlatedNotifications"),
    _rule("164", "response", "paths./{className}={id}.get.responses", "200", GET_200),
    _rule("167", "request_body", "paths./{className}={id}.patch.requestBody", "content",
          "application/merge-patch+json"),
    _rule("162", "path_operation", "paths./{className}={id}", "put", "PUT"),
    _rule("207", "schema_property", "components/schemas/NotifyMoiDeletion",
          "properties.sourceIndicator"),
]


def test_the_same_property_of_another_schema_is_not_owned():
    c = _cand("schema_property", "components/schemas/NotifyMoiDeletion",
              "properties.correlatedNotifications")
    assert skip_by_address([c], VALIDATED, "207") == ([c], [])


def test_a_response_body_another_section_has_is_owned_media_type_by_media_type():
    for media in ("application/json", "application/vnd.3gpp.object-tree-flat+json"):
        c = _cand("response", "paths./{className}={id}.get.responses", "200", [media])
        emit, owned = skip_by_address([c], VALIDATED, "189")
        assert emit == [] and owned[0][1]["section_id"] == "164"


def test_a_media_type_the_other_rule_lacks_is_not_owned():
    c = _cand("request_body", "paths./{className}={id}.patch.requestBody", "content",
              ["application/json-patch+json"])
    assert skip_by_address([c], VALIDATED, "190") == ([c], [])


def test_the_same_media_type_of_a_request_body_is_owned():
    c = _cand("request_body", "paths./{className}={id}.patch.requestBody", "content",
              ["application/merge-patch+json"])
    assert skip_by_address([c], VALIDATED, "190")[1][0][0] is c


def test_a_request_body_without_media_type_is_never_taken_as_owned():
    c = _cand("request_body", "paths./{className}={id}.patch.requestBody", "content")
    assert skip_by_address([c], VALIDATED, "190") == ([c], [])


def test_another_rule_type_at_the_same_address_is_not_owned():
    c = _cand("callback", "paths./{className}={id}", "put")
    assert skip_by_address([c], VALIDATED, "188") == ([c], [])


def test_the_section_own_rules_do_not_make_it_owned():
    c = _cand("schema_property", "components/schemas/NotifyMoiDeletion",
              "properties.sourceIndicator")
    assert skip_by_address([c], VALIDATED, "207") == ([c], [])


def test_an_address_with_the_field_glued_to_the_object_is_not_owned():
    # The form the LLM wrote in the run of 18/nov: not the address of any rule, so the
    # candidate is emitted and the Validator's duplicate check decides.
    c = _cand("path_operation", "paths./{className}={id} put", "PUT")
    assert skip_by_address([c], VALIDATED, "188") == ([c], [])


def test_spacing_does_not_change_the_address():
    c = _cand("path_operation", " paths./{className}={id} ", "put ")
    assert skip_by_address([c], VALIDATED, "188")[1][0][0] is c


def test_an_empty_address_is_never_owned():
    c = _cand("path_operation", "", "")
    assert skip_by_address([c], VALIDATED, "188") == ([c], [])


def test_media_types_are_read_out_of_a_value():
    assert media_types_of(GET_200) == {
        "application/json", "application/vnd.3gpp.object-tree-hierarchical+json",
        "application/vnd.3gpp.object-tree-flat+json"}
    assert media_types_of("$ref: 'TS28623_ComDefs.yaml#/components/schemas/Uri'") == set()
