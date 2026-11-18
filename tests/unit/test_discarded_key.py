"""Only the SAME rule is skipped as "previously discarded" (Problems N.40b).

Run 16/nov, section 209 (Type NotifyMoiChanges): attempt 1 wrote required with the
inherited header fields and was discarded (right); attempt 3 brought the right
required [moiChanges], and the Validator skipped it, because the discard was keyed by
section, rule type, source name and field only.
"""

from openapi_rulesbank.utils.pending_refs import discarded_key


def _rule(value, section="209", obj="components/schemas/NotifyMoiChanges"):
    return {"section_id": section, "rule_type": "schema_property", "source_name": "required",
            "openapi_mapping": {"openapi_object": obj, "openapi_field": "required",
                                "openapi_value": value}}


DISCARDED = {"section_id": "209", "error_type": "discard",
             "rule": _rule(["notificationId", "notificationType", "eventTime", "systemDN",
                            "moiChanges"])}


def test_the_correction_at_the_same_address_is_not_the_discarded_rule():
    corrected = {"section_id": "209", "rule": _rule(["moiChanges"])}
    assert discarded_key(corrected) != discarded_key(DISCARDED)


def test_the_same_rule_emitted_again_is_the_discarded_rule():
    again = {"section_id": "209", "rule": _rule(["notificationId", "notificationType",
                                                 "eventTime", "systemDN", "moiChanges"])}
    assert discarded_key(again) == discarded_key(DISCARDED)


def test_another_schema_with_the_same_field_is_another_rule():
    other = {"section_id": "209", "rule": _rule(["notificationId", "notificationType",
                                                 "eventTime", "systemDN", "moiChanges"],
                                                obj="components/schemas/MoiChange")}
    assert discarded_key(other) != discarded_key(DISCARDED)


def test_the_section_comes_from_the_entry_when_the_rule_lacks_it():
    rule = _rule(["moiChanges"])
    rule.pop("section_id")
    assert discarded_key({"section_id": "209", "rule": rule})[0] == "209"
