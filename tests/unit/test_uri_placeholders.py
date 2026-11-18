"""The callback key field from the definition of the delivery-URI placeholder (Problems N.38a).

The inputs are the real TS 28.532-i20 text (as the converter writes it): the
notification-mapping row of 12.1.1.2.1, and the URI-variables tables of
12.1.1.3.2.4.2 (ProvMnS, which names the field) and 12.6.1.3.2.4.2
(FileDataReporting, which does not).
"""

from types import SimpleNamespace

from openapi_rulesbank.utils.uri_placeholders import (
    definition_row, settle_callback_key, whole_uri_placeholders)

MAPPING_ROW = (
    "  notifyMOICreation                     POST          \\{notificationTarget\\}         M\n"
)

PROVMNS_CHUNK = """12.1.1.3.2 Resource definitions › 12.1.1.3.2.4 Resource \\"{notificationTarget}\\"

##### 12.1.1.3.2.4.2 URI

Resource URI: {notificationTarget}

The resource URI variables are defined in table 12.1.1.3.2.4.2-1.

Table 12.1.1.3.2.4.2-1: URI variables

  ----------------------------------------------------------------------------
  Name                 Definition
  -------------------- -------------------------------------------------------
  notificationTarget   URI of the notification target on the MnS consumer,
                       contained in the notification subscription, see
                       notificationRecipientAddress defined in clause 4.3.22.2
                       in TS 28.622 \\[11\\].

  ----------------------------------------------------------------------------
"""

FILEDATA_CHUNK = """12.6.1.3.2 Resource definitions › 12.6.1.3.2.4 Resource \\"/notificationTarget\\"

##### 12.6.1.3.2.4.2 URI

Resource URI: {notificationTarget}

Table 12.6.1.3.2.4.2-1: URI variables

  ----------------------------------------------------------------------------
  Name                 Definition
  -------------------- -------------------------------------------------------
  notificationTarget   URI of the notification target on the MnS consumer,
                       contained in the notification subscription

  ----------------------------------------------------------------------------
"""

PROVMNS_TEXT = ("URI of the notification target on the MnS consumer, contained in the "
                "notification subscription, see notificationRecipientAddress defined in "
                "clause 4.3.22.2 in TS 28.622 [11].")


def _analysis(field="", anchor="paths./{className}={id}.put", anchor_source="convention"):
    return SimpleNamespace(callback_anchor=anchor, callback_anchor_source=anchor_source,
                           callback_key_field=field, callback_key_source="",
                           callback_key_evidence="")


# ── trigger ─────────────────────────────────────────────────────────────────

def test_a_placeholder_written_as_the_whole_uri_triggers():
    assert whole_uri_placeholders(MAPPING_ROW) == ["notificationTarget"]
    assert whole_uri_placeholders("Resource URI: {notificationTarget}") == ["notificationTarget"]


def test_path_and_server_variables_do_not_trigger():
    for text in ("/{className}={id}", "{MnSRoot}/ProvMnS/{MnSVersion}/{URI-LDN-first-part}",
                 "/streams/{connectionId}", ".../{className}={id}"):
        assert whole_uri_placeholders(text) == [], text


def test_each_placeholder_is_listed_once():
    assert whole_uri_placeholders(MAPPING_ROW * 5) == ["notificationTarget"]


# ── the definition row ───────────────────────────────────────────────────────

def test_the_row_of_the_uri_variables_table_is_cut_out_with_its_clause():
    assert definition_row(PROVMNS_CHUNK, "notificationTarget") == ("12.1.1.3.2.4.2", PROVMNS_TEXT)


def test_a_definition_that_names_no_field_is_cut_out_as_written():
    clause, text = definition_row(FILEDATA_CHUNK, "notificationTarget")
    assert clause == "12.6.1.3.2.4.2"
    assert text == ("URI of the notification target on the MnS consumer, contained in the "
                    "notification subscription")


def test_a_chunk_that_only_uses_the_placeholder_has_no_row():
    assert definition_row(MAPPING_ROW, "notificationTarget") is None
    assert definition_row("Resource URI: {notificationTarget}", "notificationTarget") is None


# ── the check of Phase 2's field ─────────────────────────────────────────────

PROVMNS_DEF = [{"name": "notificationTarget", "clause": "12.1.1.3.2.4.2", "text": PROVMNS_TEXT}]
FILEDATA_DEF = [{"name": "notificationTarget", "clause": "12.6.1.3.2.4.2",
                 "text": "URI of the notification target on the MnS consumer, contained in "
                         "the notification subscription"}]


def test_a_field_written_in_the_definition_is_accepted_with_it_as_evidence():
    a = _analysis("notificationRecipientAddress")
    settle_callback_key(a, PROVMNS_DEF)
    assert a.callback_key_field == "notificationRecipientAddress"
    assert a.callback_key_source == "spec"
    assert "12.1.1.3.2.4.2" in a.callback_key_evidence


def test_a_whole_key_is_reduced_to_its_field():
    a = _analysis("{request.body#/notificationRecipientAddress}")
    settle_callback_key(a, PROVMNS_DEF)
    assert a.callback_key_field == "notificationRecipientAddress"


def test_the_placeholder_name_is_refused():
    a = _analysis("notificationTarget")
    settle_callback_key(a, PROVMNS_DEF)
    assert a.callback_key_field == ""
    assert a.callback_key_source == "unresolved"


def test_a_word_of_the_prose_is_not_a_field():
    # "subscription" is written in the FileDataReporting definition, but as prose:
    # it names no field, so the key stays unresolved.
    a = _analysis("subscription")
    settle_callback_key(a, FILEDATA_DEF)
    assert (a.callback_key_field, a.callback_key_source) == ("", "unresolved")


def test_an_invented_field_is_refused():
    a = _analysis("consumerReference")
    settle_callback_key(a, FILEDATA_DEF)
    assert a.callback_key_field == ""
    assert a.callback_key_source == "unresolved"
    assert "12.6.1.3.2.4.2" in a.callback_key_evidence


def test_a_definition_naming_no_field_leaves_the_key_unresolved():
    a = _analysis("")
    settle_callback_key(a, FILEDATA_DEF)
    assert (a.callback_key_field, a.callback_key_source) == ("", "unresolved")


def test_no_callback_clears_the_key():
    a = _analysis("notificationRecipientAddress", anchor="", anchor_source="")
    settle_callback_key(a, PROVMNS_DEF)
    assert (a.callback_key_field, a.callback_key_source, a.callback_key_evidence) == ("", "", "")


def test_no_definition_found_leaves_the_section_as_before():
    a = _analysis("notificationRecipientAddress")
    settle_callback_key(a, [])
    assert (a.callback_key_field, a.callback_key_source) == ("", "")
