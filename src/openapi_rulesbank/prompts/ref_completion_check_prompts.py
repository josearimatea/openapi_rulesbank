# src/prompts/ref_completion_check_prompts.py

"""
Prompts that check a $ref completed by code.

A rule whose $ref points at a type no section had settled is created and judged in
its own section, with that $ref target pending. The section that settles the type
completes the target by code, from what the pre-analysis recorded about the type.
These prompts check only that change, rule by rule: the Reflector always, the
Validator only when the Reflector doubts it. Whether the rule belongs, or
duplicates another, was decided where it was written.

Exports:
    ref_completion_reflector_prompt — the Reflector's check (output: ReflectionResult)
    ref_completion_validator_prompt — the Validator's confirmation (output: ValidationVerdict)
"""

from langchain_core.prompts import ChatPromptTemplate

from openapi_rulesbank.prompts.user_context import ERRATA_BLOCK

_TASK = """\
A rule that ALREADY EXISTS — written and judged in its own section, with the target of
its $ref to a type pending, because no section had stated where that type is defined —
had that target completed now, by code, because THIS section stated it. Whether the
rule belongs, is right, or duplicates another was decided in its own section: do NOT
judge it again.

Check ONLY the completion:
  1. The $ref to each settled type points at its settled target, with the name as
     settled: "#/components/schemas/<Name>" and file "" for a LOCAL type;
     "<file>#/components/schemas/<Name>" and that file for an IMPORTED one.
  2. That is the only change: the rest of the value (media type, array and items,
     allOf / oneOf / anyOf members, other $refs) and the other references are as
     they were before.
  3. The settled facts themselves are plausible: what THIS section's text — or the
     user errata, which outranks it — says about the type agrees with the origin and
     file given, and the settled name is a type (not a field or an attribute of one).
     An origin the errata states is a stated origin, even where the section text
     says nothing about it.

How the rules are shown: a reference reads "<file>#<Name>"; "(this document)#<Name>"
means file "" — the internal target "#/components/schemas/<Name>". A pending $ref was
already written in that internal form. So for a type settled as LOCAL, the completed
rule is EXPECTED to be identical to the one before: nothing had to change, and that is
a correct completion, not a missing one. Only a type settled as IMPORTED changes the
$ref (the file is added).
"""

_USER = """\
Section that settled the types: [{section_id}] {section_title}

Settled: {settled}

BEFORE (as validated in its own section, [{origin_section_id}]):
{before}

AFTER (completed here):
{after}

What THIS section says (its text):
{section_content}

""" + ERRATA_BLOCK

ref_completion_reflector_prompt = ChatPromptTemplate.from_messages([
    ("system", _TASK + """
Score 1.0 when all three hold. Score below 0.7 when one fails, and say in the reasoning
which one and why. Never suggest discarding the rule and never suggest a split: the
rule exists, only its completion is checked. Flag it when a check fails.
"""),
    ("human", _USER),
])

ref_completion_validator_prompt = ChatPromptTemplate.from_messages([
    ("system", _TASK + """
The Reflector doubted this completion; its reasoning is below. Decide yourself.
valid=True when all three hold — the completion is kept. Otherwise valid=False with
error_type='correction' and an instruction saying what is wrong. The completion is
then NOT applied: the rule stays as validated in its own section, with your
instruction as the reason. Never error_type='discard' or 'split'. Leave
new_missing_rules empty.
"""),
    ("human", _USER + """
Reflector's reasoning (score {reflector_score}):
{reflection_reasoning}
"""),
])
