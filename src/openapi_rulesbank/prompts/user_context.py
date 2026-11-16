# src/prompts/user_context.py

"""
The user's errata and the legacy YAML, as every prompt presents them.

One text, shared by every call that decides something about a rule — the
pre-analysis phases, the Extractor, the Reflector, the Validator and the $ref
completion checks — so the errata reaches each layer with the same meaning and
the same precedence, and no layer re-judges an errata-based rule against the bare
section text and calls it an Extractor mistake.

PRECEDENCE, highest first:
    1. the user's errata (main.py --aux)       -> {helper_context}
    2. the text of the specification
    3. the legacy YAML (main.py --legacy-yaml) -> {legacy_yaml_context}
    4. the modelling conventions

The errata exists to correct the specification (drafting errors, contradictions)
and to give what it does not state, for that specification and service only: so
it outranks the text. The legacy YAML is a previous release: background, below
the text.

Constants (template fragments; they carry the {helper_context} /
{legacy_yaml_context} variables, so the prompt that embeds one must be invoked
with them):
    ERRATA_BLOCK        — the errata alone
    LEGACY_YAML_BLOCK   — the legacy YAML alone
    USER_CONTEXT_BLOCK  — both, errata first
"""

ERRATA_BLOCK = """\
USER ERRATA — written by the user for THIS specification and THIS service only. It
corrects drafting errors of the specification (a wrong name, a wrong media type),
settles contradictions between its clauses, and gives information the specification
does not state (for example the file a type is imported from, or a response or media
type the text leaves out).
PRECEDENCE, highest first: (1) this errata; (2) the text of the specification — this
section and the other clauses; (3) the legacy YAML of a previous release; (4) the
modelling conventions.
Where the errata speaks, it is the answer even when the section text writes something
else: a rule that follows it is CORRECT and is never an Extractor mistake to correct,
and a rule it adds must exist. Where it is silent it decides nothing, and the
specification text rules as usual. "None provided." when the user gave none:
{helper_context}
"""

LEGACY_YAML_BLOCK = """\
LEGACY YAML — the OpenAPI document of a previous release, background only. It ranks
BELOW the specification text and the errata: use it to see how something was modelled
before, never to override what the specification or the errata states. "None
provided." when none was given:
{legacy_yaml_context}
"""

USER_CONTEXT_BLOCK = ERRATA_BLOCK + "\n" + LEGACY_YAML_BLOCK
