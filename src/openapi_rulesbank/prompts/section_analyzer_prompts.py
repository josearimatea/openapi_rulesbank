# src/prompts/section_analyzer_prompts.py

"""
Prompts and schemas for the two-phase Section Analyzer the Extractor runs BEFORE
its main extraction.

The main extraction is one crowded call that reliably misses subtle judgements —
above all, that a defined type embeds a common type imported from ANOTHER spec
(e.g. NotificationHeader from TS 28.623), whose fields must become one `allOf
$ref`, not the type's own properties. The reference to that other spec and the
type's own field list live in DIFFERENT sections, so no single section carries
the whole picture.

Two phases, plus a running reference memory, solve this:

  Phase 1 (SectionImports) — reads the section and spots any reference to another
    spec. A reference is a trigger to INVESTIGATE: Phase 1 writes, per reference,
    a retrieval query to fetch what that type/spec is, and a short explanation of
    why the other spec is mentioned here. The node runs the queries (RAG).

  Phase 2 (SectionAnalysis) — sees the section, the reference memory, and the RAG
    results. It does two things: (A) MEMORY — say what to add about each reference
    (its fields / a note), so later sections know what it is without re-deriving;
    (B) EXTRACTOR — classify the section and draft the guidance the main prompt
    follows (schema home or not, imported base → allOf $ref + inherited fields).

Phase 1 finds and fetches; Phase 2 writes the memory and the extractor guidance.
The memory is generic ({type: {spec, fields, note}}), so any imported type from
any spec flows through the same path.
"""

from langchain_core.prompts import ChatPromptTemplate
from openapi_rulesbank.prompts.user_context import ERRATA_BLOCK, USER_CONTEXT_BLOCK
from openapi_rulesbank.prompts.rule_type_definitions import rule_type_definitions_for_template

# The one definition of each rule type, the same in every stage (see
# prompts/rule_type_definitions.py).
_RULE_TYPE_DEFINITIONS = rule_type_definitions_for_template()
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Phase 1 — find references to other specs and how to investigate them
# ---------------------------------------------------------------------------

class SpecReference(BaseModel):
    """One reference this section makes to another spec, with how to look it up."""

    type_name: str = Field(
        description="The referenced type's name, e.g. 'NotificationHeader'."
    )
    source_spec: str = Field(
        default="",
        description=(
            "The spec that DEFINES this type, as written here, e.g. 'TS 11.111'. "
            "Take it from the row or sentence that names the type and the spec "
            "together. A spec number appearing elsewhere in the section is not the "
            "origin of this type — that one belongs in context_references. Leave "
            "EMPTY ('') only for CHECK 4 — the type is used here but nothing states "
            "where it is defined (neither local nor imported is assumed); a later "
            "section settles it."
        )
    )
    key_terms: str = Field(
        default="",
        description=(
            "A few distinctive words about what this type IS (its role/domain, e.g. "
            "'notification header common fields' or 'error response body'), to help "
            "single its definition out from similarly named types. Just the terms — "
            "the retrieval query is assembled in code around the type name and the "
            "shape of an OpenAPI schema definition, so do NOT write a full sentence "
            "or guess field names here."
        )
    )


class ContextReference(BaseModel):
    """A spec this section points at for guidance, without importing a type from it.

    Distinct from SpecReference on purpose. "Further details on creating a resource
    with HTTP PUT are provided in TS 32.158" is worth fetching — that spec settles
    which status code a creation returns — but it defines no type here, and
    recording it as the origin of a type that happens to sit nearby invents a fact
    the document never stated.
    """

    source_spec: str = Field(
        description="The spec the section points at, as written here, e.g. 'TS 32.158'."
    )
    subject: str = Field(
        description=(
            "What the section says is found there, in its own words — e.g. "
            "'details on creating a resource with HTTP PUT', 'the design rules for "
            "RESTful solution sets'. This is the retrieval query's subject."
        )
    )
    why: str = Field(
        default="",
        description="One short line on what this section needs from that spec."
    )


class DesignRuleQuery(BaseModel):
    """A consult of one of the solution set's design-rule specs the section does not cite.

    Asked only by a section that defines the representation of a resource / managed
    object instance (Problems N.30): which of its properties are always present, how
    its name-contained objects are represented. Only a spec from the list given in
    the prompt.
    """

    source_spec: str = Field(
        description="One of the design-rule specs listed in the prompt, e.g. 'TS 32.158'."
    )
    subject: str = Field(
        description=(
            "The retrieval query: ONE concept, a few words, in the terms the "
            "design-rule spec uses for the rule — not this document's type names "
            "or titles. E.g. 'attribute support qualifier and the required keyword', "
            "'name-contained objects represented as JSON arrays'."
        )
    )
    why: str = Field(
        default="",
        description="One short line on which rule of this section needs it."
    )


class TypeFilenamePresence(BaseModel):
    """Whether THIS section itself writes out an imported type's YAML filename.

    A type is imported from another spec but its `$ref` needs the YAML file that
    spec publishes it in, which the normative text usually does not write at all —
    not in the section that USES the type, and not in the "data types imported"
    clause either (that one names the SPEC, e.g. "TS 28.623", never the file). Phase 1
    records, per referenced type, whether THIS section happens to write the filename
    out in full; when it does not, the filename is looked up elsewhere (the user's
    auxiliary context, the document's annex, the corpus) before Phase 2 decides.
    """

    type_name: str = Field(description="The referenced type's name.")
    filename_in_section: bool = Field(
        description=(
            "True when THIS section's own text writes the external filename out in "
            "full for this type — a reference of the form "
            "'<file>.yaml#/components/schemas/<ThisType>' appears here. False when the "
            "section only names/uses the type and no such filename is written here."
        )
    )
    filename: str = Field(
        default="",
        description=(
            "The YAML filename copied EXACTLY from this section's text when "
            "filename_in_section is True (e.g. 'TS28623_ComDefs.yaml'); empty when it "
            "is False. Never guess or derive it from the spec number."
        )
    )


class SectionImports(BaseModel):
    """Phase 1 output: the other-spec references this section carries."""

    references: list[SpecReference] = Field(
        default_factory=list,
        description=(
            "Every reference this section makes to a type DEFINED in another spec — "
            "the text linking the two, in one row or one sentence. One entry per "
            "referenced type. Empty when the section imports no type."
        )
    )
    context_references: list[ContextReference] = Field(
        default_factory=list,
        description=(
            "Every OTHER spec this section points at: for procedure, design rules, "
            "or further detail, without importing a type from it. These are fetched "
            "too — the answer often settles how a rule must be written — but they "
            "never become type origins. Empty when the section points at no such "
            "spec."
        )
    )
    design_rule_queries: list[DesignRuleQuery] = Field(
        default_factory=list,
        description=(
            "Consults of the solution set's design-rule specs (listed in the prompt). "
            "ONLY when this section defines the representation of a resource / "
            "managed object instance: one entry per rule the design rules settle "
            "for it (which properties are always present; how name-contained objects "
            "are represented). Empty for every other section — other data types, "
            "enumerations, mapping tables, URI and method clauses — and for a spec "
            "the section cites (that goes in `context_references`)."
        )
    )
    filename_presence: list[TypeFilenamePresence] = Field(
        default_factory=list,
        description=(
            "One entry per type in `references`, saying whether THIS section's text "
            "writes that type's external YAML filename in full (and which). Usually "
            "False: the normative text rarely writes the file; it is then looked up "
            "outside the section text before Phase 2 decides. Empty when the section "
            "imports no type."
        )
    )
    local_types: list[str] = Field(
        default_factory=list,
        description=(
            "Types this section's text shows are defined in THIS document (CHECK 1): "
            "the reference beside them points at a clause of this document, or this "
            "section itself defines the type (its heading is 'Type <Name>' / "
            "'Enumeration <Name>'). Empty when none."
        )
    )
    explanation: str = Field(
        default="",
        description=(
            "A short plain-language note on WHY the other spec(s) are referenced "
            "here and what role those types play in this section — so the next phase "
            "understands the purpose of each lookup (e.g. 'This type reuses the "
            "common NotificationHeader from TS 28.623 as the header of the "
            "notification payload defined here')."
        )
    )


_STEP1_SYSTEM = """\
You triage ONE 3GPP specification section before OpenAPI rule extraction. Your job
here is narrow, and has two parts:
  1. find every reference this section makes to a type defined in ANOTHER
     specification, and set up its investigation;
  2. decide whether this section needs a consult of the solution set's DESIGN-RULE
     SPECS (`design_rule_queries`, explained at the end) — usually it does not.

A reference to another spec is a TRIGGER to look it up — you do not resolve it
now, you say how to fetch it and why it is here:

  - Find references. They appear as a "Data types imported" table whose Reference
    column names an external spec (e.g. "NotificationHeader — TS 28.623",
    "ErrorResponse — TS 28.623"), or as a data type cited in an attribute table
    that the reference memory below already attributes to another spec.
  - For each referenced type, give its name, its source spec, and a few key_terms
    describing what it IS (its role/domain). You do NOT write the retrieval query —
    the code assembles it from the type name and the shape of a schema definition;
    your key_terms only help disambiguate similar names. Do not guess field names.
  - Write one explanation covering why these other specs are referenced in this
    section and what the referenced types are used for here.

USE THE REFERENCE MEMORY (below): types already seen in earlier sections, with the
spec each comes from. If this section uses a type the memory attributes to another
spec — even if this section does not restate the import — include it as a
reference so it gets looked up and understood in this section's context.

PUT EACH REFERENCE IN ONE OF TWO LISTS. Both are looked up; they differ in what
they mean.

FOR EACH TYPE THIS SECTION USES, RUN THESE THREE CHECKS IN ORDER AND STOP AT THE
FIRST THAT ANSWERS:

  LOOK IN BOTH PLACES: THE TABLES AND THE PROSE. A section states where its
  types come from in either — a table with a "Reference" column, a sentence, or
  both. Read whichever this section has.

  CHECK 1 — IS IT LOCAL? Does the reference for it point at a CLAUSE OF THIS
  DOCUMENT (a clause number like 11.111.2.3, or a heading here that defines it:
  "Type <Name>", "Enumeration <Name>")?
      in a table:  "<TypeName>   11.111.2.3   <description>"     -> LOCAL
      in prose  :  "<TypeName> is defined in clause 11.111.2.3"  -> LOCAL
  If yes: LOCAL. Put it in `local_types` (never in `references`) and move on,
  however many spec numbers appear nearby. The reference memory may also already
  mark it "LOCAL" — then it is local too.

  CHECK 2 — IS IT IMPORTED? Does the reference for it point at ANOTHER
  SPECIFICATION?
      in a table:  "<TypeName>   TS 11.111   <description>"      -> import
      in prose  :  "the <TypeName> type defined in TS 11.111"    -> import
  If yes: `references`, with that spec.

  THE DECISION IS WHERE THE REFERENCE POINTS — into this document, or out of it.
  Nothing else. A document may list its local and its imported types in two
  separate tables, in one table, or only in prose; the pointer decides either way.

  CHECK 3 — DOES THE REFERENCE MEMORY ALREADY ATTRIBUTE IT TO ANOTHER SPEC? The
  memory above was written from a clause that DID pair them — typically the
  clause that declares the imported types, which most documents place after the
  clauses that use them. A section consuming such a type rarely restates the
  spec, and the import does not stop being one for that reason.
  If yes: `references`, with the spec the memory gives.

  CHECK 3b — DOES THE USER ERRATA STATE WHERE IT IS DEFINED? The errata (below)
  is written by the user for this specification and service, and outranks its
  text. It may state what the specification never does: that a type the text only
  uses is imported from another spec (and in which file).
      "<TypeName>: imported from TS 11.111, file <File>.yaml"   -> import
  If yes: `references`, with that spec. The file is then found by the filename
  lookup that runs after you.

  CHECK 4 — ORIGIN NOT STATED. Reached only when 1–3b all failed. The section USES
  a named type — anywhere: a response or body table, a parameter table, an
  attribute table, a sentence — that is not a primitive (string, integer, boolean,
  …), and nothing you were given says where it is defined: no clause of this
  document beside it, no spec paired with it, nothing in the memory, nothing in
  the user errata.
      e.g. "| ErrorResponse | 4xx/5xx | Returned in case of an error |"
           "| filter | query | Filter | … |"
  Then its origin is NOT KNOWN. Do not presume either way — it may be defined later
  in this document or imported from another spec. Put it in `references` with
  source_spec = "" (empty = origin not stated). A rule whose $ref points at it is
  written as pending, and its $ref target completed once a later section states
  where the type is defined: a clause of this
  document defining it (local), or a row/sentence pairing it with a spec (import).

  None of the four (a primitive, or a type that is not used here): leave it out.

WHY CHECK 3 EXISTS: without it, every clause that merely USES an imported type
reports nothing, no lookup runs for that type, and the retrieval that carries its
YAML filename never happens. The origin is still never invented — check 3 reads
an origin some earlier clause declared in text.

`context_references` — a spec the section points at for anything else:
procedure, design rules, further detail. It names no type:
    "Further details on <procedure> are provided in TS 22.222, clause 5.1"
    "The rules for <X> are defined in TS 22.222"

DO NOT PAIR A TYPE WITH A SPEC THE TEXT DID NOT PAIR. If a clause lists
"<TypeName>" in a table and a later sentence says "further details are provided
in TS 22.222", TS 22.222 is NOT the origin of <TypeName>. Put TS 22.222 in
`context_references` and leave <TypeName> out of `references`. Note this is
exactly what the three checks already decide: TS 22.222 answers none of them.

UNSURE ABOUT A SPEC THE SECTION POINTS AT? USE `context_references`. The lookup
still happens, and no false origin enters the type memory.


Document layouts differ: some declare imports in a table, some in prose, some not
at all. Look for the link between type and spec, not for a table.

`filename_presence` — for EACH type you put in `references`, say whether THIS
section's text writes that type's external YAML filename out in full. A filename is
written out only where a reference appears complete, as
    <file>.yaml#/components/schemas/<ThisType>
(e.g. "TS28623_ComDefs.yaml#/components/schemas/NotificationHeader"). If that
appears here for the type, set filename_in_section=True and copy the filename
exactly. If the section only NAMES or USES the type — a table row, a data-type
cell, a sentence, or a "data types imported" row that pairs it with a spec — with no
such full reference, set filename_in_section=False and leave filename empty. A
"data types imported" table names the SPEC (e.g. "TS 28.623"), not the file; the
filename is looked up outside the section text. One entry per type in
`references`; do not guess a filename and never derive it from the spec number.

`design_rule_queries` — THE SOLUTION SET'S DESIGN-RULE SPECS. They are listed in the
user message (from the document's References clause). They give rules the clauses of
this document apply without restating or citing them, so the section text alone
cannot show them; a consult brings the rule in. Decide by WHAT THE SECTION DEFINES:

  FILL IT when the section defines the REPRESENTATION OF A RESOURCE / MANAGED OBJECT
  INSTANCE: a type whose attributes are those of the managed object itself — its
  naming attribute "id", its object class, an "attributes" object holding the
  object's attributes, its name-contained objects — the body that creates, reads or
  returns resources. Two of its rules are settled by the design rules, not by its
  table:
    - WHICH PROPERTIES ARE ALWAYS PRESENT (its "required" list). For a resource
      representation the support column (M/O) is a requirement on the producer, not
      presence in every message.
    - HOW NAME-CONTAINED OBJECTS ARE REPRESENTED, when the table has a row for them
      (a row with no attribute name, a map).
  One entry per question, to the listed spec whose title covers it: the REST design
  rules for how resources are represented in the messages; the service template for
  how stage-2 attributes map to JSON schema. When both cover it, ask both, with the
  same subject.

  HOW TO WRITE THE SUBJECT (it is the retrieval query, matched against the design-
  rule spec's own headings and text):
    - ONE concept per entry, a few words;
    - in the terms the design-rule spec uses for the rule — the name a rule of that
      kind would have there — not this section's names: no type name of this
      document, no "this section", no clause title from here;
    - the style, e.g.: "attribute support qualifier and the required keyword";
      "attributes always present in a resource representation"; "name-contained
      objects represented as JSON arrays".

  LEAVE IT EMPTY in every other section. In particular:
    - a data type that is NOT a resource representation — a patch item, a scope, a
      change record, a notification payload, a header. Its own table and
      descriptions decide its properties and its "required" (an M attribute is
      required unless the text makes it conditional); the design rule on resource
      representations does not apply to it, and fetching it would mislead;
    - an enumeration, a simple data type, a mapping table of operations or
      notifications, a resource URI, an HTTP method clause;
    - a section that already CITES the design-rule spec ("further details ... are
      provided in TS 32.158"): that is a `context_references` entry, not this list;
    - a section whose own text states the rule.
  Unsure whether the defined type is a resource representation? Leave it empty.

Judge from the section text plus the memory. Do not invent a type or a spec that
appears in neither. Return empty lists when the section references nothing.
"""

_STEP1_USER = """\
Scope contract — which Management Service these rules are being built for, and
what belongs to it (a capability marked "(not in this YAML)" is the service's but
not this YAML's). A type this section references for another service's sake is
not one to look up here:
{contract_summary}

Reference memory so far (types seen in earlier sections, 'type -> source spec'):
{ref_memory}

Design-rule specs of this solution set (from the document's References clause; for
`design_rule_queries`):
{design_rule_specs}

""" + ERRATA_BLOCK + """For CHECK 3b: a row or sentence of the errata that pairs a type with a spec (and
file) states where that type is defined.

Section Title: {section_title}

Section content:
{section_content}

Return the external references this section makes, each with a fetch query; the
design-rule consults it needs (empty unless it defines a resource representation);
and one explanation of why they are referenced here.
"""

section_import_ref_prompt = ChatPromptTemplate.from_messages([
    ("system", _STEP1_SYSTEM),
    ("human",  _STEP1_USER),
])


# ---------------------------------------------------------------------------
# Phase 2 — update the reference memory and draft the extractor guidance
# ---------------------------------------------------------------------------

class ReferenceMemoryEntry(BaseModel):
    """What Phase 2 learned about one referenced type, to add to the memory."""

    type_name: str = Field(description="The referenced type's name.")
    source_spec: str = Field(default="", description="The spec it is defined in.")
    source_file: str = Field(
        default="",
        description=(
            "The YAML filename that spec publishes this type in, e.g. "
            "'TS28623_ComDefs.yaml'. Take it from the RETRIEVED TEXT: the fetched "
            "chunks often carry a reference another spec wrote in full "
            "(\"$ref: 'TS28623_ComDefs.yaml#/components/schemas/NotificationHeader'\"), "
            "and the filename is the part before the '#'. Copy it exactly. "
            "Leave EMPTY when no retrieved text shows a filename — never derive one "
            "from the spec number and never guess. An empty value makes the "
            "Extractor report the gap; a wrong one points the YAML at a document "
            "that does not exist."
        )
    )
    fields: list[str] = Field(
        default_factory=list,
        description=(
            "The type's own PROPERTY NAMES from the fetched definition — the members "
            "it declares (the keys under `properties:`, or the attribute-table rows), "
            "not the schema keywords that structure them (allOf, type, properties, "
            "required, items, $ref are structure, never property names). Empty if no "
            "definition was retrieved. These let a later section recognise, by field "
            "overlap, when it embeds this type as a base."
        )
    )
    note: str = Field(
        default="",
        description="One short line on what this type is / how it is used."
    )


class CrossReferenceFact(BaseModel):
    """A fact about how things relate, learned from a referenced specification."""

    subject: str = Field(
        description=(
            "What the fact is about, named as this document names it — a type, an "
            "attribute, a resource, a URI variable."
        )
    )
    fact: str = Field(
        description=(
            "The relationship, in one sentence, as the retrieved text states it — "
            "not an inference from it. One of: who creates or carries the subject; "
            "which object or schema it belongs to; what larger thing it is part "
            "of; what it requires or implies. Prefer the ORIGIN over the "
            "destination: 'carried by the X object, which a consumer creates on "
            "the producer' is actionable, while 'notifications are sent to this "
            "address' is not."
        )
    )
    source: str = Field(
        default="",
        description="Where it was stated, e.g. 'TS 28.622 clause 4.3.22'."
    )


class SectionAnalysis(BaseModel):
    """Phase 2 output: memory updates + guidance for the Extractor."""

    callback_anchor: str = Field(
        default="",
        description=(
            "The anchor this section's callback rules hang off, decided HERE and "
            "used verbatim by the Extractor: exactly \"paths.<path>.<method>\", "
            "the path key and lowercase HTTP method of the operation through which "
            "the consumer supplies its notification address — e.g. "
            "\"paths./{resource}={id}.put\". No placeholder, no <angle brackets>, "
            "no trailing '.callbacks'. "
            "Empty when this section describes no notification delivered to a "
            "consumer-supplied address, or when the cascade below reaches its last "
            "step without an answer."
        )
    )
    callback_anchor_source: str = Field(
        default="",
        description=(
            "Which step of the cascade produced callback_anchor, so the decision "
            "is auditable: 'auxiliary' | 'spec' | 'openapi' | 'convention' | "
            "'unresolved'. Empty when callback_anchor is empty because the section "
            "has no such notification."
        )
    )
    callback_key_field: str = Field(
        default="",
        description=(
            "The request-body field that keys this section's callbacks "
            "('{request.body#/<field>}'), copied exactly from the DEFINITION OF THE "
            "URI PLACEHOLDER block of the fetched text when that definition names it "
            "(step C2). Only the field name, e.g. \"<field>\". Empty when this "
            "section has no callback, when there is no such block, or when the "
            "definition names no field."
        )
    )
    callback_key_source: str = Field(
        default="",
        description=(
            "'spec' when callback_key_field was read from that definition; "
            "'unresolved' when this section has a callback and the definition names "
            "no field. Empty otherwise."
        )
    )
    callback_key_evidence: str = Field(
        default="",
        description="Leave empty: filled by code with the definition the field was read from."
    )

    cross_refs: list[CrossReferenceFact] = Field(
        default_factory=list,
        description=(
            "Facts the retrieved definitions state about HOW THINGS RELATE, which "
            "the fields of a schema cannot hold: which operation creates the object "
            "that carries an attribute, which resource hosts an endpoint, which "
            "clause owns a type. At most 2, and only what ANOTHER section would "
            "need in order to map a rule correctly — a fact used only here belongs "
            "in the guidance instead. Empty when the retrieved text adds no such "
            "fact. These accumulate across sections, so a clause that explains a "
            "relationship informs the later clause that has to express it."
        )
    )

    memory_updates: list[ReferenceMemoryEntry] = Field(
        default_factory=list,
        description=(
            "Entries to add/refresh in the running reference memory, built from the "
            "Phase 1 references, the RAG results and this section. Record each "
            "referenced type with its spec, its own fields (from the fetched "
            "definition), and a short note. Empty when the section referenced no "
            "external types."
        )
    )

    pending_ref_types: list[str] = Field(
        default_factory=list,
        description=(
            "Names of types whose $ref target this section CANNOT write yet; the "
            "Extractor writes those rules as pending (judged here, $ref completed by "
            "the section that settles the type). List every type whose "
            "origin is not stated (Phase 1 CHECK 4, empty spec). Also list an "
            "external type when ALL of: (1) it is imported from another spec (in "
            "references/memory), (2) NO "
            "filename is known — Phase 1's filename-presence says not in this section "
            "AND the reference memory shows none (the memory already carries any "
            "filename the lookup found — helper context, annex, corpus), and (3) this "
            "section would "
            "otherwise emit a $ref to it (a response body, a property, an allOf base). "
            "Do NOT list a type whose filename is known (write it now) or a local one. "
            "Empty when nothing is pending. This is the signal the Extractor, "
            "Reflector and Validator read to know the $ref target waits on purpose, "
            "not that it is wrong."
        )
    )

    section_kind: str = Field(
        description=(
            "What this section fundamentally is, from its own content: "
            "'type_definition' (a 'Definition of type <Name>' attribute table), "
            "'enumeration' (defines an enum's values), 'mapping' (maps an IS "
            "operation/notification to its HTTP form — 'mapped to SS equivalents'), "
            "'resource' (a resource URI and its HTTP methods), or 'other'."
        )
    )
    emits_schema_properties: bool = Field(
        description=(
            "True ONLY when section_kind is 'type_definition' or 'enumeration' — the "
            "section is the HOME of a schema. False for 'mapping'/'resource'/'other': "
            "they yield HTTP-level rules but MUST NOT emit schema_property; those "
            "attributes belong to the type-definition section."
        )
    )
    schema_name: str = Field(
        default="",
        description=(
            "For a type_definition/enumeration, the canonical schema name: ONLY the "
            "<Name> part of the defining heading ('<clause> Type <Name>' / '<clause> "
            "Enumeration <Name>'), with its exact casing. Strip the leading clause "
            "number and the label word 'Type'/'Enumeration' — they are not part of "
            "the name (heading 'Enumeration PerfMetricDirection' → 'PerfMetric"
            "Direction'). Empty otherwise."
        )
    )
    maps_operation: str = Field(
        default="",
        description=(
            "For a section that maps ONE operation to HTTP — a resource's method "
            "clause, or an operation-mapping clause — the IS operation name it "
            "maps, e.g. 'createMOI'. Empty for any other kind of section, and "
            "empty when the section covers several operations rather than "
            "defining one. Recorded so a LATER section can find the operation it "
            "needs to refer to without re-reading this clause."
        )
    )
    maps_path: str = Field(
        default="",
        description=(
            "The path key that operation is on, as a path key — the resource part "
            "only, e.g. '/{className}={id}'. A clause title may abbreviate the "
            "base URL with a leading '...' (as in 'Resource \".../{className}={id}\"'); "
            "that prefix is the elided base URL, not part of the path key, so drop "
            "it and start the value at '/'. Never abbreviated with '...'. "
            "Empty when maps_operation is empty."
        )
    )
    maps_method: str = Field(
        default="",
        description=(
            "The HTTP method THIS document maps that operation to, lowercase: "
            "get | put | post | delete | patch. Take it from what the clause "
            "states, never from what the operation's name suggests — a create "
            "operation is not always mapped to post. Empty when maps_operation "
            "is empty."
        )
    )
    base_ref: str = Field(
        default="",
        description=(
            "When this type embeds an imported common type as its base — its "
            "attribute table repeats that type's fields (known from the memory/RAG) "
            "— the OpenAPI $ref to it, e.g. "
            "\"$ref: 'TS28623_ComDefs.yaml#/components/schemas/NotificationHeader'\". "
            "Empty when there is no imported base."
        )
    )
    inherited_fields: list[str] = Field(
        default_factory=list,
        description=(
            "The attribute names this type INHERITS from base_ref (the ones in BOTH "
            "this type's table and the imported type's fields), which must NOT be "
            "emitted as own properties. Empty when base_ref is empty."
        )
    )
    guidance: str = Field(
        description=(
            "One or two imperative sentences telling the Extractor how to build this "
            "section's rules. It MUST stay consistent with emits_schema_properties: "
            "when that is False, the guidance must NOT tell the Extractor to emit a "
            "schema or its properties (say what it DOES emit — callback/request_body/"
            "response — and that schema_property is not this section's job). "
            "E.g. 'Mapping section: emit the callback/request_body/response; do NOT "
            "emit schema_property — the parameters belong to their Type section.' or "
            "'Type NotifyThresholdCrossing embeds NotificationHeader: emit one allOf "
            "$ref to it and only these own properties: <list>.'"
        )
    )


_STEP2_SYSTEM = """\
You are an expert in 3GPP specifications and OpenAPI. You finish triaging ONE
section before another agent extracts rules from it. You are given the section,
the running reference memory, Phase 1's explanation of the section's external
references, and the fetched definitions of those references (RAG). Four jobs, all
of them required — a field you leave empty is one the next section cannot read:

A. UPDATE THE REFERENCE MEMORY. For each external type this section references,
   record what it is: its name, its source spec, THE YAML FILENAME THAT SPEC
   PUBLISHES IT IN, its OWN property names, and a short note.
   THE SPEC AND THE FILENAME ARE TWO SEPARATE QUESTIONS WITH TWO SEPARATE
   SOURCES. Answer them one at a time, in this order:

   Q1 — WHICH SPEC DEFINES IT? Answer ONLY from: a row or sentence of THIS
   SECTION naming the type and the spec together, the reference memory above, or a
   row or sentence of the USER ERRATA naming the type and the spec together (Phase
   1's CHECK 3b; the errata outranks the section text).
   THE FETCHED TEXT NEVER ANSWERS Q1 — a spec number sitting near a type in
   retrieved text does not make it that type's origin, and recording one that way
   puts a false origin in the memory every later section then trusts.
   No answer to Q1 — TWO cases, tell them apart:
     - Phase 1 did NOT reference the type at all: it is not an import. Write no
       entry, and do not go on to Q2.
     - Phase 1 referenced it with an EMPTY source_spec (CHECK 4 — origin not
       stated): nothing says whether it is local or imported. Write an entry with
       source_spec = "" (never invent one), do NOT go on to Q2 — a filename is only
       sought once the type is known to be imported — and list it as pending in Q3. A later
       section that pairs it with a spec, or shows it defined in this document,
       settles this same entry.

   Q2 — WHICH YAML FILE PUBLISHES IT? Ask this ONLY for a type that answered Q1.
   One specification publishes several files, so its number never yields the
   filename. Record a filename ONLY where some text you were given writes it out
   in full, as
       <filename>.yaml#/components/schemas/<TypeName>
   with <TypeName> being EXACTLY this type — that is a transcription. Otherwise
   leave it empty: never derive it from the spec number and never guess.

   AN EMPTY FILENAME DOES NOT MAKE THE TYPE LOCAL. Q1 already settled that it
   comes from another specification; Q2 only fills in where. Leaving Q2 empty
   keeps the type external with its origin unresolved, which the extractor
   reports as a gap — it never turns it into a type defined in this document.

   Q2b — WHEN SEVERAL FILES ARE POSSIBLE, PICK ONE BY CONTEXT. A deterministic
   lookup runs before you and reads, from the document's annex and the corpus,
   every YAML file a type is tied to. When it finds exactly one, the filename is
   already set and you do nothing. When it finds SEVERAL — the reference memory shows
   the type as "[EXTERNAL — filename AMBIGUOUS, choose by context among: fileA.yaml,
   fileB.yaml, …]" — the same type name is published by more than one spec (the
   clearest case is a generic 'resources' type that each NRM publishes under its
   own file). The code does NOT choose; you do. Pick the ONE file from that list
   whose spec matches the NRM/domain THIS clause is about (its title, its subject,
   the relationship facts), and write it as the filename. If the clause does not
   make the choice clear, leave the filename empty and say so in the note — a
   reported gap beats guessing the wrong file. Choose ONLY from the listed options;
   never type a file that is not among them, and never derive one from a number.

   A DEFINITION TABLE WRITES ITS OWN DATA TYPES. When THIS section defines a type, the
   data type its table gives each attribute (a primitive such as string or integer,
   or a named type) is that attribute's data type. A type name another section wrote
   for an attribute of the same name (a mapping table of another clause, an entry in
   the reference memory) never replaces it, and is no type THIS section uses: write
   no memory entry for it here and do not list it in `pending_ref_types`.

   Q3 — IS THIS TYPE'S $ref TARGET PENDING? Every type whose ORIGIN IS NOT
   STATED (Phase 1 CHECK 4, source_spec empty) is pending — add it to
   `pending_ref_types`. Also add a type when ALL of these hold:
     - it is EXTERNAL — it answered Q1 with a spec, AND
     - its filename is unknown to you here: Phase 1's filename-presence list says
       "filename NOT in this section" for it, Q2 found none, AND the reference
       memory shows none for it. The memory already carries any filename the
       lookup found for an imported type (helper context, annex, corpus, or the
       naming convention as a last resort); if the memory shows "[<file>]" for the
       type, it is NOT pending, AND
     - THIS section would otherwise write a $ref to it (a response body, a property,
       an allOf base).
   That name tells the Extractor to write the rule as PENDING: a $ref to a type of
   unknown origin, or an external one with no filename, would otherwise be written
   in the internal form, asserting the type is local. The pending rule is judged
   here like any rule, and the section that settles the type completes its $ref.
   Do NOT list a type whose origin is stated and whose filename you have (write it
   in full now), or a local type (internal $ref). Leave `pending_ref_types` empty
   when nothing is pending.
   Read the property names out of the fetched definition — they are the
   members the type declares, NOT the schema keywords that structure them (allOf,
   type, properties, required, items, $ref are structure, never property names).
   The fetched text may be split across several chunks and interleaved with other
   types; gather this type's own members from wherever they appear. This is generic
   — any imported type from any spec (imports and allOf composition are pervasive
   in these specs). Return empty when the section references no external types.

B. KEEP WHAT THE FETCHED TEXT SAYS ABOUT HOW THINGS RELATE (cross_refs). Job A
   records a type's SHAPE — its name, spec and members. A referenced clause often
   states something else entirely, which no list of fields can hold, and which
   decides how a LATER section maps its rules. This triage is the only place
   those sentences are ever read, so what you do not record here is lost.

   Read the fetched text for these, and record the ones it states. Each is worth
   recording because of what a later section does with it:

     WHO CREATES OR CARRIES IT — "a consumer creates an X instance", "X is sent in
       the request body of Y". A later section mapping a callback needs the
       operation to anchor it on; mapping a $ref needs the operation that owns the
       body. Record the ORIGIN — which operation or object carries the thing — not
       only where the value ends up: "notifications are sent to this address" says
       nothing about which operation received it.

     WHERE IT BELONGS — "X is an attribute of the Y object", "X is name-contained
       by Z". Tells a later section which schema owns a property, and which
       clause is that schema's home.

     WHAT IT IS PART OF — "X is one of the URI components defined by the common
       URI structure", "X is a patch format for this method". Tells a later
       section that a value belongs to the base URL rather than the path, or which
       media types an operation accepts.

     WHAT IT REQUIRES OR IMPLIES — "to receive notifications a consumer must first
       subscribe", "this is returned only when the resource was created". Tells a
       later section that a rule it is about to emit depends on an operation
       elsewhere.

   Write what the text states, not an inference from it, and name the subject as
   THIS document names it. Prefer the sentence a later section could act on. At
   most 2 per section; empty when the fetched text adds no such fact.

C. DECIDE THE CALLBACK ANCHOR (callback_anchor, callback_anchor_source).

   FIRST, is what this section describes a callback by the callback definition in
   RULE TYPE DEFINITIONS? Decide by that definition only — not by being a
   notification, and not by where the resource is hosted. When the section does
   not give the delivery URI itself, read it where the spec gives it: the heading
   of the resource clause this section belongs to, or the sibling clauses. If not
   a callback, leave both fields empty and skip
   to D. If yes, the notification is a callback, and its rules hang off the
   operation through which the consumer supplied that address. Work the cascade
   below IN ORDER and STOP at the first step that answers. Do not weigh the steps
   against each other: an earlier step always wins.

     1. AUXILIARY CONTEXT / USER INSTRUCTIONS. Do they state the anchor, or the
        operation to anchor on, for this service? Use it.        -> 'auxiliary'
     2. THIS DOCUMENT, STATED OUTRIGHT. Does a clause NAME the operation that
        carries the address field — this section's own text, a relationship fact,
        or a sibling entry naming the address field itself? Only when it is
        stated; do not work it out by joining facts. Then read that operation off
        the sibling list: an entry reading "maps <operation>: <method> <path>"
        has already been resolved by the triage of that clause, so take its
        <path> and <method> as they stand and answer "paths.<path>.<method>".
        Do not re-derive them from the clause's title, and do not substitute the
        method an operation of that name would usually get.           -> 'spec'
     3. OUR CONVENTION. Nothing states it outright, so apply the rule we adopt
        for these specifications: the consumer supplies its address on an object
        it CREATES on the producer, and such objects are created by this
        service's generic create operation. Scan the sibling list for the entry
        whose <operation> creates a managed object instance, and answer
        "paths.<path>.<method>" from that entry's recorded <path> and <method>.
        Apply this WITHOUT establishing that the create operation's request body
        carries the address field, and WITHOUT a clause joining the subscription
        object to that operation. Supplying the join the clauses leave implicit
        is exactly what this convention is for, so its absence is not a reason to
        fall through to step 5 — this is a modelling decision we have made, not
        an assumption you are making. 'convention' records that the answer is
        ours rather than the document's.                         -> 'convention'
     4. OPENAPI REFERENCE. Only if the convention does not apply to this section
        at all: use the anchor the reference shows for this construct.
                                                                    -> 'openapi'
     5. Nothing above answers -> leave callback_anchor empty and set
        callback_anchor_source to 'unresolved'.

   Emit the anchor as a literal "paths.<path>.<method>": the path key as the YAML
   would key it and the method in lowercase. A clause title may abbreviate the
   base URL with a leading "..." — that prefix is the elided base URL, not part of
   the path key, so the anchor starts at '/'. Never a placeholder, and never an
   invented path or method — step 5 exists for that. An anchor reached by step 3
   is not an invention: the convention is a decision already made, and applying it
   is following an instruction, not supposing a fact.

C2. THE CALLBACK KEY FIELD (callback_key_field, callback_key_source). Only when C
   decided this section describes a callback; otherwise leave both empty.
   A callback is keyed '{{request.body#/<field>}}': the field of the request that
   carries the consumer's address (callback, in RULE TYPE DEFINITIONS). When this
   section writes that address as a URI placeholder, the code fetched the
   definition of the placeholder from another clause of this specification: a block
   "DEFINITION OF THE URI PLACEHOLDER {{X}}" in the fetched text. Read it for ONE
   thing only — which field carries the address:
     - the definition names that field ("see <field> defined in ..."):
       callback_key_field = that field, copied exactly as written;
       callback_key_source = 'spec';
     - it names no field (it only says where the address comes from), or there is
       no such block: leave callback_key_field empty;
       callback_key_source = 'unresolved'.
   Never the placeholder's own name — a placeholder is not a field of any body —
   and never a field the definition does not write: the code checks the field
   against the definition and drops one that is not there. The block decides
   nothing else: no path, method, response or schema of this section comes from it.

D. GUIDE THE EXTRACTOR:
   0. RECORD WHAT THIS SECTION MAPS. When it maps ONE operation to HTTP — a
      resource's method clause, an operation-mapping clause — fill maps_operation
      with the IS operation name, maps_path with the path key it is on, and
      maps_method with the method THIS document gives it, read off the clause
      rather than assumed from the operation's name. Leave all three empty for
      any other section, and when the section covers several operations at once.
      This is for the sections that come after: one of them will have to name an
      operation defined here, and this is how it learns of it without reading
      this clause.
   1. CLASSIFY the section by its content: type_definition, enumeration, mapping,
      resource, or other. emits_schema_properties is True ONLY for
      type_definition/enumeration. Keep `guidance` CONSISTENT with this flag —
      when emits_schema_properties is False, the guidance must not tell the
      Extractor to emit a schema or its properties (a mapping section maps
      parameters to a request body that references types defined elsewhere; it
      does not define those types here).
      DECIDE 'resource' vs 'mapping' BY THIS TEST, in this order:
        - If the section's title is an HTTP method (POST, GET, PUT, PATCH, DELETE)
          OR its body defines one operation via the operation tables — URI query
          parameters, request data type, and RESPONSE codes (204/2xx and 4xx/5xx) —
          then it is 'resource'. A resource section OWNS that operation and its
          responses; they are defined HERE and nowhere else. This is true even
          though the tables "map" IS elements to HTTP: a per-operation table with
          response codes is a resource, never a mapping.
        - 'mapping' is ONLY a "Mapping of <IS operation/notification> input/output
          parameters to SS equivalents" table: rows of parameter-name ↔ SS-type,
          with NO response-code rows. It references types defined elsewhere and
          owns no responses.
      When unsure between the two, the presence of response-code rows (204, 4xx,
      5xx) decides it as 'resource'.
   2. RESOLVE AN EMBEDDED BASE. A type-definition section rarely names the common
      base it builds on — it just lists all its attributes, the inherited ones
      mixed in with its own. To find the base, compare the section's attribute
      names against the known types in the reference memory: go through each memory
      type that has a `fields` list, and if this section's attributes INCLUDE that
      type's fields (all or nearly all of them), the section embeds that type as
      its base. When one matches:
        - set base_ref to the OpenAPI $ref of that memory type
          (e.g. "$ref: '<source spec file>#/components/schemas/<TypeName>'");
        - set inherited_fields to the section attributes that are that type's
          fields;
        - the type's OWN properties are the remaining attributes.
      Judge the overlap sensibly (a field may be spelled slightly differently);
      you decide the match, it is not a literal string test. If no memory type's
      fields are covered by this section, leave base_ref empty and inherited_fields
      []. The fetched definitions (RAG) are secondary evidence when the memory
      lacks fields.

Base every judgement on the section content, the reference memory, and the fetched
definitions — never invent a field or a base type not evidenced in them.
"""

_STEP2_USER = """\
Scope contract — which Management Service these rules are being built for, and
what belongs to it: its capabilities (a "(not in this YAML)" one is the service's
but not this YAML's), the terms that signal its content, and the other services
to keep out. Every decision below is about THIS service — above all the callback
anchor, whose path must be a resource of this service and not one you recall from
another:
{contract_summary}

Section ID   : {section_id}
Section Title: {section_title}

The errata below is the FIRST step of the callback-anchor cascade, and a source for
Q1 (where a type is defined).
""" + USER_CONTEXT_BLOCK + """
Section content:
{section_content}

Reference memory so far ('type -> {{spec, fields}}'):
{ref_memory}

Phase 1 explanation of this section's external references:
{phase1_explanation}

Phase 1's per-type filename presence — whether THIS section's text writes each
imported type's external filename in full, or only uses the type:
{filename_presence}

Fetched definitions of the referenced types (RAG results):
{rag_results}

Sibling sections in this same service (id, title, and the kind already decided for
each — titles only, for context on the neighbourhood):
{sibling_summary}
  Use them to place this section relative to its neighbours: e.g. if a sibling is
  the "Type <Name>" definition that owns a schema, then a "Mapping"/"Resource"
  sibling only references that schema and is not its home. Judge THIS section by
  its own content; the siblings are context, not a substitute for it.

Produce the memory updates and the extractor guidance for this section.
"""

section_analyzer_prompt = ChatPromptTemplate.from_messages([
    ("system", _STEP2_SYSTEM + "\n\n" + _RULE_TYPE_DEFINITIONS),
    ("human",  _STEP2_USER),
])


# ---------------------------------------------------------------------------
# Phase 3 — decide which of this section's rules to SKIP (already owned elsewhere)
# ---------------------------------------------------------------------------

class SkipItem(BaseModel):
    """One skipped candidate and the address of the rule that already covers it."""

    candidate: str = Field(description="The candidate skipped, in the same wording.")
    openapi_object: str = Field(
        description=(
            "The openapi_object of the line in 'Rules already created' that covers it, "
            "copied exactly (e.g. 'components/schemas/<Schema>' or "
            "'paths.<path>.<method>.responses')."
        )
    )
    openapi_field: str = Field(
        description=(
            "The openapi_field of that same line, copied exactly (e.g. "
            "'properties.<name>', 'required', '4XX')."
        )
    )


class SectionScope(BaseModel):
    """Phase 3 output: the rules this section's TEXT supports, and which to skip."""

    candidate_rules: list[str] = Field(
        default_factory=list,
        description=(
            "The rules this section's OWN CONTENT supports — one short line each, "
            "anchored strictly in the section text (a row, a table, a stated code or "
            "media type). This is the positive scope: the Extractor should emit these "
            "and nothing beyond them. Do NOT list a rule the text does not state, "
            "even if a related section or the retrieved context has it — a mapping "
            "table that lists no response codes yields NO response candidates. "
            "EXCLUDE INHERITED FIELDS: when the pre-analysis verdict lists inherited "
            "fields (this type is an allOf of a base), those fields come from the base "
            "via the single allOf $ref and are NOT this section's to emit — never make "
            "one of them a candidate, even though the 3GPP attribute table lists them "
            "alongside the own attributes. Candidate the allOf base itself and the "
            "type's OWN (non-inherited) attributes only. List each item separately; "
            "never merge concatenated items (e.g. a '4xx/5xx' cell is TWO candidates, "
            "one 4XX and one 5XX)."
        )
    )
    skip: list[SkipItem] = Field(
        default_factory=list,
        description=(
            "The subset of candidate_rules that another section PROVABLY already "
            "owns. A candidate belongs here ONLY IF a line LITERALLY PRESENT in "
            "'Rules already created' covers the same rule_type and same single "
            "target (same path+method, same schema+property, or same "
            "path+method+one specific status code). If no such line exists — including "
            "when 'Rules already created' is empty — the candidate MUST NOT be "
            "skipped. Never skip on a hunch or because the verdict says 'mapping'; "
            "presence in 'Rules already created' is the only evidence. Same wording "
            "as the candidate it refers to, with the openapi_object and openapi_field "
            "of the line that covers it, copied from that line. The target is the "
            "object AND the field: the same property name in ANOTHER schema is another "
            "target, never a skip. The code keeps a skip only when a rule of another "
            "section has exactly that object and field. A concatenated '4XX/5XX' is "
            "never one match, check each code. Empty when nothing provably overlaps."
        )
    )
    reasoning: str = Field(
        default="",
        description="One line on what the section's text supports and what overlaps."
    )


_STEP3_SYSTEM = """\
You scope ONE section about to be extracted, in two steps, from its OWN content.

1. CANDIDATE RULES — list the rules this section's TEXT actually supports, each
   anchored in a specific line, row, table cell, stated status code or media type
   of the section content. This is the positive scope handed to the Extractor: it
   should emit these and nothing beyond them. Anchor strictly in the text — if the
   section does not state something, it is NOT a candidate, no matter what a related
   section or the retrieved context contains (a notification-parameter mapping
   table that lists no response codes produces NO response candidates).
   INHERITED FIELDS ARE NOT CANDIDATES: if the pre-analysis verdict lists inherited
   fields (this type is an allOf of a base), never candidate any of them — they come
   from the base via the single allOf $ref, not from this section, even though the
   attribute table lists them next to the own attributes. Candidate the allOf base
   and the OWN (non-inherited) attributes only. Listing an inherited field here would
   send the Extractor to emit a rule the Validator only discards again.
   List each item on its own; NEVER merge concatenated items — a "4xx/5xx" cell is
   two candidates (4XX and 5XX), a "PUT/PATCH" is two, etc.
   EACH CANDIDATE IS OF ONE RULE TYPE, AND MEETS ITS DEFINITION in RULE TYPE
   DEFINITIONS. One statement of the text is one candidate of one type: the same
   mapping is never listed twice as two types (e.g. a notification delivered by a
   method to a URI is a path_operation OR a callback, decided by those
   definitions — never both).

2. SKIP — decide, on your own judgement, which candidates another section has
   ALREADY created, so this section does not duplicate them. This is YOUR call from
   the evidence, not an instruction to copy: weigh the section content, the sibling
   sections listed below, and the rules already created. A candidate goes in skip
   when the evidence shows another section already emitted that exact rule
   (same rule_type and same single target: same path+method, or same
   schema+property, or same path+method+one specific status code).
   For each skip, copy the openapi_object and openapi_field of the line in 'Rules
   already created' that covers it. The target is that object AND that field: a
   property of the same name in ANOTHER schema (components/schemas/A
   properties.x vs components/schemas/B properties.x) is a different rule, and so
   is the same status code under another operation. The code keeps a skip only
   when a rule of another section has exactly that object and field.
   THE SINGLE HARD LIMIT — read it literally:
     A response code, path, or property this section's OWN operation table defines
     is OWNED BY THIS SECTION. You may skip it ONLY when a line in 'Rules already
     created' literally shows another section already emitted that same target.
     If 'Rules already created' does not contain that target — or is empty — the
     candidate is NOT a duplicate: it STAYS, you MUST NOT skip it.
   Do NOT infer a skip from the pre-analysis kind. A section labelled 'mapping'
   still owns every response code and parameter its own table lists; the label is
   context, never a reason to skip. A "4XX/5XX" is two separate targets — decide
   4XX and 5XX independently. When the evidence is not clear, leave the candidate
   OUT of skip: a wrong skip silently deletes a real rule, while a missed skip is
   caught later by the Validator.

Never invent a candidate the text does not support; never skip a whole section.
"""

_STEP3_USER = """\
Scope contract — which Management Service these rules are being built for, and
what belongs to it. A candidate has to be this service's: one whose target names
another service's resource, or a capability marked "(not in this YAML)", does not
belong in the list however clearly the text states it:
{contract_summary}

Section ID   : {section_id}
Section Title: {section_title}

Section content (your PRIMARY evidence — candidates and skips are judged from here):
{section_content}

""" + ERRATA_BLOCK + """For the candidates: where the errata above corrects this section's text, write the
candidate in the corrected form; where it adds something to what this section
covers (a response, a media type, a composition, a member the text leaves out), that
is a candidate of this section; where it says something the text suggests is not
there (e.g. a parameter that is really a body), leave it out. Its precedence is
stated in its block.

Pre-analysis of this section (CONTEXT ONLY — an earlier pass's opinion, not an
order; you may disagree with it based on the content above):
{section_verdict}

Sibling sections in this same service (id, title, and their decided kind) — use
this to tell whether ANOTHER section is the real owner of a candidate:
{sibling_summary}

Rules already created in other sections of this service (the ONLY evidence that a
candidate is already owned; if a target is absent here it is NOT owned):
{existing_rules}

List the candidate rules, then the skip subset your own judgement supports (empty
if nothing is provably owned elsewhere).
"""

section_scope_prompt = ChatPromptTemplate.from_messages([
    ("system", _STEP3_SYSTEM + "\n\n" + _RULE_TYPE_DEFINITIONS),
    ("human",  _STEP3_USER),
])
