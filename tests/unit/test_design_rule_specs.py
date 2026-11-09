# tests/unit/test_design_rule_specs.py

"""
The design-rule specs of a solution set, read from the References clause (Problems
N.30) — no external deps. Found by the role their title states, not by number.
"""

from openapi_rulesbank.utils.parsers import design_rule_specs, parse_sections

DOC = r"""# 1 Scope

text

# 2 References

\[11\] 3GPP TS 28.622: \"Telecommunication management; Generic Network Resource
Model (NRM) Integration Reference Point (IRP); Information Service (IS)\".

\[15\] 3GPP TS 32.158: \"Management and orchestration; Design rules for
REpresentational State Transfer (REST) Solution Sets (SS)\".

\[33\] 3GPP TS 32.160 \" Management and orchestration; Management
service template \".

\[47\] 3GPP TS 32.404: \"Performance Management (PM); Performance
measurements; Definitions and template\".

\[36\] IETF RFC 6902: \"JavaScript Object Notation (JSON) Patch\".

# 3 Definitions

text
"""


def test_the_design_rule_specs_are_found_by_their_role():
    kept, _ = parse_sections(DOC)
    assert [r["spec"] for r in design_rule_specs(kept)] == ["TS 32.158", "TS 32.160"]


def test_a_measurement_template_is_not_a_design_rule_spec():
    kept, _ = parse_sections(DOC)
    assert "TS 32.404" not in [r["spec"] for r in design_rule_specs(kept)]


def test_no_references_clause_gives_none():
    kept, _ = parse_sections("# 1 Scope\n\ntext\n")
    assert design_rule_specs(kept) == []
