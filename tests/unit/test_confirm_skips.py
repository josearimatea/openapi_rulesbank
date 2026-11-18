"""A Phase 3 skip stands only on a rule another section validated at that object+field (N.40a).

Run 16/nov, section 207 (Type NotifyMoiDeletion): the scope skipped
properties.correlatedNotifications because 206 had created it for NotifyMoiCreation —
the same property of another schema — and the rule was lost.
"""

from openapi_rulesbank.prompts.section_analyzer_prompts import SkipItem
from openapi_rulesbank.utils.parsers import confirm_skips


def _rule(section, obj, field):
    return {"section_id": section, "rule_type": "schema_property",
            "openapi_mapping": {"openapi_object": obj, "openapi_field": field,
                                "openapi_value": "x"}}


VALIDATED = [
    _rule("206", "components/schemas/NotifyMoiCreation", "properties.correlatedNotifications"),
    _rule("198", "paths./{className}={id}.put.callbacks.notifyMOIDeletion.post.responses", "4XX"),
    _rule("207", "components/schemas/NotifyMoiDeletion", "properties.sourceIndicator"),
]


def test_the_same_property_of_another_schema_is_not_a_skip():
    item = SkipItem(candidate="NotifyMoiDeletion defines correlatedNotifications",
                    openapi_object="components/schemas/NotifyMoiDeletion",
                    openapi_field="properties.correlatedNotifications")
    kept, dropped = confirm_skips([item], VALIDATED, "207")
    assert (kept, dropped) == ([], [item])


def test_a_skip_naming_the_other_schema_still_needs_the_rule_to_exist_there():
    # Even copied from the line of 206, the skip is kept only because that rule
    # exists — the address it names is 206's own.
    item = SkipItem(candidate="correlatedNotifications",
                    openapi_object="components/schemas/NotifyMoiCreation",
                    openapi_field="properties.correlatedNotifications")
    kept, _ = confirm_skips([item], VALIDATED, "207")
    assert kept == [item]


def test_a_rule_validated_elsewhere_at_the_same_address_is_a_skip():
    item = SkipItem(candidate="notifyMOIDeletion POST 4XX",
                    openapi_object="paths./{className}={id}.put.callbacks.notifyMOIDeletion.post.responses",
                    openapi_field="4XX")
    kept, dropped = confirm_skips([item], VALIDATED, "199")
    assert (kept, dropped) == ([item], [])


def test_another_status_code_of_the_same_operation_is_not_a_skip():
    item = SkipItem(candidate="notifyMOIDeletion POST 5XX",
                    openapi_object="paths./{className}={id}.put.callbacks.notifyMOIDeletion.post.responses",
                    openapi_field="5XX")
    assert confirm_skips([item], VALIDATED, "199") == ([], [item])


def test_the_section_own_rules_do_not_justify_a_skip():
    item = SkipItem(candidate="sourceIndicator",
                    openapi_object="components/schemas/NotifyMoiDeletion",
                    openapi_field="properties.sourceIndicator")
    assert confirm_skips([item], VALIDATED, "207") == ([], [item])


def test_a_skip_without_an_address_is_dropped():
    item = SkipItem(candidate="something", openapi_object="", openapi_field="")
    assert confirm_skips([item], VALIDATED, "207") == ([], [item])


def test_spacing_does_not_change_the_address():
    item = SkipItem(candidate="4XX",
                    openapi_object=" paths./{className}={id}.put.callbacks.notifyMOIDeletion.post.responses ",
                    openapi_field="4XX ")
    assert confirm_skips([item], VALIDATED, "199")[0] == [item]
