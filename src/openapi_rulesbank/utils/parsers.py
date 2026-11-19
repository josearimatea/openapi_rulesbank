# src/utils/parsers.py

"""
Parsing utilities specific to 3GPP specification documents.

These functions were originally in nodes/reader.py. They are moved here so
that parsing logic is reusable and testable independently from the node.

Functions:
    parse_sections(md_text) — splits a Markdown document into filtered section dicts
"""

import re
from qdrant_3gpp_rag.spec_sections import split_sections

from openapi_rulesbank.config.settings import FILTER_SYMBOLIC_TITLES, FILTER_BY_KEYWORDS

# Keywords used to filter sections relevant to OpenAPI rule extraction.
# Used only when FILTER_BY_KEYWORDS = True in settings.py.
# Organized by the rule_type each group targets. Add terms after reviewing
# the target document to avoid discarding valid sections.
RELEVANT_KEYWORDS = [
    # path_operation — HTTP method mappings to IS operations
    'operation', 'http', 'method', 'put', 'get', 'post', 'patch', 'delete',
    'resource', 'uri', 'url', 'path',
    # schema_property — NRM attribute/data model definitions
    'attribute', 'property', 'schema', 'type', 'integer', 'string', 'boolean',
    'nrm', 'class', 'yang', 'template',
    # path_parameter / query_parameter — URI variables and query string params
    'parameter', 'query', 'filter', 'scope', 'version',
    # response — HTTP response codes and payloads
    'response', 'status',
    # request_body — payload definitions
    'request', 'body', 'payload', 'content',
    # security_scheme — authentication and authorization
    'security', 'oauth', 'authentication', 'authorization', 'bearer', 'token',
    # General OpenAPI / 3GPP terms
    'openapi', 'mapping', 'stage', 'json', 'api',
]


def _has_real_words(title: str) -> bool:
    """
    Returns True if the title contains at least one word with 3+ letters.
    Used to discard symbolic titles like '+---+---+' or '====' that appear
    in 3GPP document cover-page tables.
    Controlled by FILTER_SYMBOLIC_TITLES in settings.py.
    """
    return bool(re.search(r'[a-zA-Z]{3,}', title))


def format_section_verdict(verdict: dict | None) -> str:
    """Render one section's pre-analysis verdict for a Reflector/Validator prompt.

    verdict is section_analysis_by_id[section_id] = {section_kind,
    emits_schema_properties, base_ref, inherited_fields}, or None when the
    pre-analyzer produced nothing for the section. Kept to a couple of lines so the
    prompt context stays flat — only the current section's entry is ever passed.
    """
    if not verdict:
        return "No pre-analysis verdict for this section."
    home = verdict.get("emits_schema_properties", False)
    lines = [
        f"section_kind: {verdict.get('section_kind', 'unknown')}",
        f"is_schema_home: {home}",
    ]
    if verdict.get("base_ref"):
        lines.append(f"embedded base: {verdict['base_ref']}")
        lines.append(f"inherited fields (not own): {verdict.get('inherited_fields', [])}")

    # What this clause maps, and where its callbacks hang. Both were DECIDED in
    # the pre-analysis, from the sibling clauses this section cannot see: the
    # section's own text names the delivery method and never the owning
    # operation. A reviewer (Reflector or Validator) given only the section content therefore reads a correct
    # anchor as wrong and "corrects" it to the method the text does mention.
    op, path, method = (verdict.get("maps_operation", ""),
                        verdict.get("maps_path", ""),
                        verdict.get("maps_method", ""))
    if op and path and method:
        lines.append(f"this clause maps: {op} -> {method} {path}")
    if verdict.get("callback_anchor"):
        lines.append(
            f"callback anchor (decided in pre-analysis, source: "
            f"{verdict.get('callback_anchor_source', '?')}): "
            f"{verdict['callback_anchor']}"
        )
        lines.append(
            "  Callback rules of this section MUST hang off that anchor: "
            "\"<anchor>.callbacks.<notificationName>\". It was resolved from "
            "clauses this section does not contain, so do NOT re-derive it from "
            "this section's text and do NOT rewrite its method to the one the "
            "section mentions — the section describes how the notification is "
            "DELIVERED (POST), while the anchor is the operation through which "
            "the consumer SUPPLIED its address."
        )
    elif verdict.get("callback_anchor_source") == "unresolved":
        lines.append(
            "callback anchor: UNRESOLVED — the pre-analysis could not determine "
            "it. A callback rule here has no verified anchor; treat a missing one "
            "as a reported gap, not as a rule to invent an anchor for."
        )

    # The field that keys those callbacks, read off the definition of the
    # delivery-URI placeholder — a clause this section does not contain — and
    # checked by code against that definition (Problems N.38a).
    if verdict.get("callback_key_field"):
        lines.append(
            f"callback key (decided in pre-analysis from "
            f"{verdict.get('callback_key_evidence', '')}): "
            f"'{{request.body#/{verdict['callback_key_field']}}}'"
        )
        lines.append(
            "  Callback rules of this section are keyed with that field. A key using "
            "the URI placeholder's own name is wrong: a placeholder is not a field "
            "of any request body."
        )
    elif verdict.get("callback_key_source") == "unresolved":
        lines.append(
            f"callback key: UNRESOLVED — the definition of the delivery-URI "
            f"placeholder ({verdict.get('callback_key_evidence', '')}) names no "
            f"request-body field. A key using the placeholder's own name is wrong; "
            f"a missing field is a reported gap."
        )

    # Types whose $ref target this section could not write yet (origin not stated,
    # or external with no filename). Their rules are here and judged like any rule;
    # only that $ref target waits for the section that settles the type.
    pending = verdict.get("pending_ref_types", []) or []
    if pending:
        lines.append(
            f"pending $ref types (target pending on purpose, NOT wrong): {pending}. A "
            "rule of this section whose $ref points at one of these types is judged "
            "like any other rule. Only the target of that $ref is pending: where the "
            "type is defined is not settled yet, and the section that settles it "
            "completes the target. Do NOT fail, flag or correct a rule for that "
            "target, and do not report it as missing."
        )

    # The rules the pre-analysis (Phase 3) found another section already owns. The
    # Extractor skipped them on purpose, so they are never missing here — every stage
    # that lists missing rules reads this, not only the Reflector.
    # Each entry carries the object+field another section validated (the code decides
    # it by address, skip_by_address). Said outright, because a reviewer widened a skipped
    # callback to the responses this section owns under it (Problems N.40c: run
    # 16/nov, 198 discarded notifyMoiChanges 204/5XX as "owned by another section").
    skip = (verdict.get("skip_rules") or "").strip()
    if skip and not skip.startswith("None"):
        lines.append(
            "rules another section already owns (pre-analysis, Phase 3) — skipped here "
            "on purpose, NEVER missing in this section. Each entry names, after "
            "\"already:\", the one object and field that the other section created, "
            "and only that object and field is owned elsewhere. A rule of this "
            "section at another object or field — a response, a request body or a "
            "parameter under the same path, operation or callback — is not covered by "
            "the entry: judge it as any other rule of this section.\n" + skip
        )

    # Filenames built by the naming convention (no source gave them).
    fallback = verdict.get("fallback_filenames", {}) or {}
    if fallback:
        lines.append(
            f"filenames built by convention (last resort): {fallback}. No source — "
            "user auxiliary context, the document's annex, the corpus — gave the YAML "
            "file of these types, so it was built as TS<spec>_ComDefs.yaml. A rule "
            "whose $ref uses one of them is scored at the acceptance floor (0.5), "
            "flagged, and its reasoning says the lookup found nothing and the "
            "convention was used."
        )
    return "\n".join(lines)


def build_sibling_summary(
    section_title: str,
    parsed_sections: list[dict],
    analysis_by_id: dict,
    exclude_id: str,
    levels: int = 3,
) -> str:
    """A light summary of the sibling clauses in the same service block.

    Siblings share the section's clause prefix at `levels` (e.g. "12.1.1" groups a
    solution set's clauses). Each line is id + title + the kind already decided for
    it (from section_analysis_by_id), plus which operation it maps when it maps
    one. Titles only — no content — so a prompt can see the neighbourhood's shape
    without ballooning. Empty when there are no siblings.

    The grouping is the whole solution set, not the sub-block a clause sits in:
    an operation is mapped in one sub-block (".1.x") and the resource it acts on
    is defined in another (".3.x"), so a narrower prefix puts a clause and the
    operation it needs in different groups. That is 59 title-only lines here
    against 19, for ~3.8k characters — cheap beside the retrieved spec chunks the
    same prompt already carries.

    Shared by the Extractor (whose triage resolves an anchor from it), the
    Reflector and the Validator. The titles are the ONLY place a canonical name
    appears in full — "12.1.1.2.4 Notification notifyMOIAttributeValueChanges" —
    while a section's own data-type table may spell the same notification
    differently. A reviewer without this list can check that a name has the right
    SHAPE but not that it is the right NAME, and will accept whatever spelling the
    section's table happens to carry.
    """
    def prefix(title: str) -> str:
        head = title.strip().split(" ", 1)[0]
        return ".".join(head.split(".")[:levels])

    my_prefix = prefix(section_title)
    if not my_prefix:
        return ""
    lines = []
    for s in parsed_sections:
        if s["section_id"] == exclude_id:
            continue
        if prefix(s["title"]) != my_prefix:
            continue
        verdict = analysis_by_id.get(s["section_id"], {})
        kind = verdict.get("section_kind", "not yet analyzed")
        op, path, method = (verdict.get("maps_operation", ""),
                            verdict.get("maps_path", ""),
                            verdict.get("maps_method", ""))
        maps = f" — maps {op}: {method} {path}" if op and path and method else ""
        lines.append(f"  [{s['section_id']}] {s['title'][:60]} — {kind}{maps}")
    return "\n".join(lines)


def discards_for_section(validation_errors: list[dict], section_id: str) -> list[dict]:
    """The Validator's discard errors for one section, from state['validation_errors'].

    A single source of truth for "which rules were discarded in this section" — the
    Extractor (to not re-emit them), the Validator (to skip re-validating them), and
    the Reflector (to not re-list them as missing) all need the same set, so they
    all filter through here instead of repeating the predicate.
    """
    out = []
    for e in (validation_errors or []):
        if e.get("error_type") != "discard":
            continue
        rule = e.get("rule", {})
        sid = e.get("section_id", "") or rule.get("section_id", "")
        if sid == section_id:
            out.append(e)
    return out


def format_rule(rule: dict) -> str:
    """One rule as the Reflector and Validator must see it whenever it compares against it: whole.

    Every list of rules they read — the section's other rules, the ones already
    validated, the discarded and the corrected — goes through here. A summary cut
    to a few words, or one without the object, hides where the rule points: a reviewer
    shown "POST" without its path took an existing path operation for a missing one.
    """
    m = rule.get("openapi_mapping", {}) or {}
    return (
        f"  [{rule.get('rule_type', '?')}] source_name={rule.get('source_name', '')!r}\n"
        f"    rule_text : {rule.get('rule_text', '')}\n"
        f"    object    : {m.get('openapi_object', '')}\n"
        f"    field     : {m.get('openapi_field', '')}\n"
        f"    value     : {m.get('openapi_value', '')}\n"
        f"    references: {format_references(m)}"
    )


_PATH_ROOT = re.compile(r"^paths\.(/[^.]*)")


def _address_root(rule: dict) -> str:
    """The path or the schema a rule's address belongs to: 'paths./x' or 'components/schemas/X'."""
    obj = (rule.get("openapi_mapping", {}) or {}).get("openapi_object", "") or ""
    m = _PATH_ROOT.match(obj)
    if m:
        return f"paths.{m.group(1)}"
    if obj.startswith("components/schemas/"):
        return "/".join(obj.split("/")[:3])
    return ""


def validated_elsewhere(section_rules: list[dict], validated_rules: list[dict],
                        section_id: str) -> list[dict]:
    """Rules validated in OTHER sections on a path or schema this section's rules use.

    The stages that list missing rules see only the section's own rules. A rule that
    exists elsewhere is not missing here — a parameter at the path level applies to
    every operation of that path — and asking for it again only brings it back as a
    duplicate, or at another address, as a redundant rule.
    """
    roots = {r for r in (_address_root(x) for x in section_rules) if r}
    return [r for r in validated_rules
            if r.get("section_id") != section_id and _address_root(r) in roots]


# A media type as RFC 6838 writes it (type/subtype), read out of a rule's value.
_MEDIA_TYPE = re.compile(r"\b(?:application|text|multipart|image|audio|video|message|model|font)/[A-Za-z0-9][\w.+-]*", re.I)


def _address(rule_type: str, obj: str, field: str) -> tuple[str, str, str]:
    return ((rule_type or "").strip(), " ".join((obj or "").split()),
            (field or "").replace(" ", ""))


def media_types_of(value) -> set[str]:
    """The media types a rule's value writes ('application/json; $ref ...' -> {...})."""
    return {m.lower() for m in _MEDIA_TYPE.findall(str(value or ""))}


def skip_by_address(candidates: list, validated_rules: list[dict],
                    section_id: str) -> tuple[list, list]:
    """Phase 3's candidates split into (to emit, already owned) — by address, not by the LLM.

    A candidate is already owned when a rule validated in ANOTHER section has the same
    rule type, object and field, and — when the candidate carries media types — every
    one of them (several request bodies or response bodies share one object and
    field; only the media type tells them apart). A request_body candidate with no
    media type is never taken as owned: it cannot be told from the others.
    (Problems N.40a: run 16/nov, 207 lost NotifyMoiDeletion.correlatedNotifications to
    a skip the LLM judged from NotifyMoiCreation's; 18/nov, an exact check of what the
    LLM copied from the existing lines only proved those lines existed.)
    `candidates` have rule_type, openapi_object, openapi_field, media_types.
    Returns (emit, owned) where owned is [(candidate, the rule that owns it)].
    """
    others: dict[tuple, list[dict]] = {}
    for r in validated_rules or []:
        if r.get("section_id") == section_id:
            continue
        m = r.get("openapi_mapping", {}) or {}
        key = _address(r.get("rule_type", ""), m.get("openapi_object", ""),
                       m.get("openapi_field", ""))
        others.setdefault(key, []).append(r)
    emit, owned = [], []
    for c in candidates or []:
        key = _address(getattr(c, "rule_type", ""), getattr(c, "openapi_object", ""),
                       getattr(c, "openapi_field", ""))
        media = {x.strip().lower() for x in (getattr(c, "media_types", None) or []) if x.strip()}
        owner = None
        if all(key) and not (key[0] == "request_body" and not media):
            for r in others.get(key, []):
                if not media or media <= media_types_of(
                        (r.get("openapi_mapping", {}) or {}).get("openapi_value", "")):
                    owner = r
                    break
        (owned.append((c, owner)) if owner else emit.append(c))
    return emit, owned


_OPERATION_OBJECT = re.compile(r"^(paths\./[^.]*)\.(get|put|post|delete|options|head|patch|trace)$")


def path_level_counterpart(rule: dict, validated_rules: list[dict]) -> list[dict]:
    """The same parameter, already validated at the PATH level, for an operation's parameter.

    OpenAPI 3.0.1, Path Item Object, parameters: "A list of parameters that are
    applicable for all the operations described under this path. These parameters
    can be overridden at the operation level, but cannot be removed there." So a
    parameter written at an operation (paths./x.delete) with the same location and
    name (the same openapi_field) as one at its path (paths./x) is either a
    redundant copy or an override. The code only finds it; the Validator decides
    which (Problems N.35). [] for any other rule.
    """
    m = rule.get("openapi_mapping", {}) or {}
    field = (m.get("openapi_field") or "").replace(" ", "")
    op = _OPERATION_OBJECT.match((m.get("openapi_object") or "").strip())
    if not op or not field.startswith("parameters["):
        return []
    path_obj = op.group(1)
    out = []
    for r in validated_rules or []:
        rm = r.get("openapi_mapping", {}) or {}
        if r is rule:
            continue
        if ((rm.get("openapi_object") or "").strip() == path_obj
                and (rm.get("openapi_field") or "").replace(" ", "") == field):
            out.append(r)
    return out


def format_rules(rules: list[dict], empty: str = "None") -> str:
    """Several rules, each whole (format_rule); `empty` when there are none."""
    return "\n".join(format_rule(r) for r in (rules or [])) or empty


def format_discards(discards: list[dict]) -> str:
    """Render discard errors for a prompt: the whole rule and the whole reason."""
    if not discards:
        return "None"
    return "\n".join(
        f"{format_rule(e.get('rule', {}))}\n"
        f"    DISCARDED : {e.get('instruction', 'discarded')}"
        for e in discards
    )


def corrections_for_section(validation_errors: list[dict], section_id: str) -> list[dict]:
    """The Validator's correction errors for one section, from validation_errors.

    A correction means the rule EXISTS but needs a fix — so its target must not be
    listed as missing. The missing-side phases (Reflector Fase 2, Validator Stage 3)
    use this to avoid duplicating a target as both correction and missing.
    """
    out = []
    for e in (validation_errors or []):
        if e.get("error_type") != "correction":
            continue
        rule = e.get("rule", {})
        sid = e.get("section_id", "") or rule.get("section_id", "")
        if sid == section_id:
            out.append(e)
    return out


def format_references(mapping: dict) -> str:
    """Render a rule's `references` for a prompt: "file#schema" per entry, or none."""
    refs = (mapping or {}).get("references") or []
    return ", ".join(
        f"{r.get('file') or '(this document)'}#{r.get('schema_name', '')}" for r in refs
    ) or "none"


def format_corrections(corrections: list[dict]) -> str:
    """Render correction errors for a prompt: the whole rule and the whole fix asked."""
    if not corrections:
        return "None"
    return "\n".join(
        f"{format_rule(e.get('rule', {}))}\n"
        f"    BEING CORRECTED: {e.get('instruction', '')}"
        for e in corrections
    )


def is_content_empty(content: str) -> bool:
    """True when a section body carries no prose of its own.

    An umbrella clause is split from its children, so its body is left holding
    only their markdown markers ("#", "###") or nothing. Such a section states
    nothing to extract. This is a FACT about the text (no alphanumeric content),
    not a relevance judgement — used to keep the Planner from selecting these
    sections and the Extractor from mining the RAG context for them. It does NOT
    remove the section from the document (the ContractBuilder's locator still sees
    every heading); it only guards selection and extraction downstream.
    """
    stripped = content.strip()
    return not stripped or not re.search(r'[a-zA-Z0-9]', stripped.replace("#", ""))


def _is_embedded_openapi_annex(title: str, content: str) -> bool:
    """
    Returns True for an annex section that embeds a finished OpenAPI document.

    3GPP specs append the resulting YAML in an annex ("OpenAPI document
    <name>.yaml", body starting with `openapi: <version>`). Rules must be derived
    from the specification text, not copied from that answer — and for a release
    whose YAML does not exist yet the annex is absent anyway.
    """
    body = content.lstrip()
    return "openapi document" in title.lower() and bool(
        re.match(r'openapi:\s*\d', body)
    )


# The specs whose role is to give the DESIGN RULES of a solution set (TS 32.158
# "Design rules for REST Solution Sets", TS 32.160 "Management service template",
# TS 29.501 "Principles and Guidelines for Services Definition"). Known by their
# title in the References clause, not by number (Problems N.30). "template" alone
# would also take TS 32.404 ("Performance measurements; Definitions and template").
_DESIGN_RULES_TITLE = re.compile(
    r"design rules|principles and guidelines|service template", re.IGNORECASE)
_REFERENCE_ENTRY = re.compile(
    r'^\\?\[\w+\\?\]\s+3GPP\s+(?P<spec>T[SR]\s*\d+\.\d+)\s*:?\s*(?P<title>.*)$', re.S)


def design_rule_specs(sections: list[dict]) -> list[dict]:
    """The design-rule specs the document lists in its References clause.

    Each entry: {"spec": "TS 32.158", "title": "..."}. The References clause is the
    section titled "<n> References" (a section of its own since the qdrant cut, N.29);
    each paragraph of it is one entry. [] when the document has none.
    """
    refs = next((s for s in sections
                 if re.match(r"^\d*\s*References$", (s.get("title") or "").strip())), None)
    if not refs:
        return []
    found: list[dict] = []
    for para in re.split(r"\n\s*\n", refs.get("content", "")):
        m = _REFERENCE_ENTRY.match(" ".join(para.split()))
        if not m:
            continue
        title = m.group("title").replace("\\", "").strip().strip('".').strip()
        spec = " ".join(m.group("spec").split())
        if _DESIGN_RULES_TITLE.search(title) and spec not in {f["spec"] for f in found}:
            found.append({"spec": spec, "title": title})
    return found


def parse_sections(md_text: str) -> tuple[list[dict], list[dict]]:
    """
    Splits a Markdown document into sections and separates relevant from excluded.

    HOW IT WORKS:
        1. Cuts the document with qdrant_3gpp_rag's split_sections, the same cut
           its chunking (and so the RAG index of this document) uses: every heading
           level, ATX and setext, pandoc {#attrs} removed from the title, and the
           clause titles the document left as plain text (unstyled_titles=True).
           One cut for every repo; see qdrant_3gpp_rag/spec_sections.py.
        2. The text before the first heading (the cover page) is excluded as
           "front_matter".
        3. If FILTER_SYMBOLIC_TITLES is True, discards sections whose title contains
           no real words (e.g. cover-page table borders like '+------+---+').
        4. Excludes the annex embedding the finished OpenAPI document.
        5. If FILTER_BY_KEYWORDS is True, discards sections that contain none of the
           RELEVANT_KEYWORDS. Disabled by default — enable only after validating the
           keyword list covers all relevant terminology in the target document.
        6. Returns both the surviving sections and the excluded ones (with reasons).

    Returns:
        tuple(kept, excluded) where each element is a list[dict]:
          kept:
            section_id (str) — sequential index of the kept section
            title      (str) — the section heading text, without {#attrs}
            content    (str) — the body text of the section, up to the next heading
          excluded:
            section_id (str) — index in the document
            title      (str) — section header text
            reason     (str) — "front_matter" | "symbolic_title" | "openapi_annex"
                               | "keyword_filter"
    """
    sections: list[dict] = []
    excluded: list[dict] = []

    for i, sec in enumerate(split_sections(md_text, unstyled_titles=True)):
        title, content = sec.title, sec.body

        if not sec.heading:
            excluded.append({"section_id": str(i), "title": title, "reason": "front_matter"})
            continue

        # Discard sections with symbolic/non-word titles (e.g. cover-page tables)
        if FILTER_SYMBOLIC_TITLES and not _has_real_words(title):
            excluded.append({"section_id": str(i), "title": title, "reason": "symbolic_title"})
            continue

        # Heading-only sections (a parent clause whose body is just its children's
        # markdown markers) are deliberately KEPT: the umbrella clause that names
        # each Management Service is one of them, and the ContractBuilder's locator
        # needs it to find the target service's block. Dropping them made the
        # locator fall back to another service's clause entirely.

        # Discard the annex embedding the finished OpenAPI document. Extracting
        # from it would copy the answer instead of deriving it from the spec — and
        # a new release has no such annex until the YAML exists.
        # The content IS kept on this excluded entry (only for the annex), so the
        # reader can consult it for ONE narrow purpose: resolving the YAML filename
        # of an external $ref whose type is already known to be imported. It is
        # never fed back into extraction — excluded sections do not reach the
        # Planner — so the "do not derive rules from the annex" rule stands.
        if _is_embedded_openapi_annex(title, content):
            excluded.append({"section_id": str(i), "title": title,
                             "reason": "openapi_annex", "content": content})
            continue

        # Optionally filter by keywords (disabled by default — see settings.py)
        text = f"{title}\n{content}".lower()
        if FILTER_BY_KEYWORDS and not any(kw in text for kw in RELEVANT_KEYWORDS):
            excluded.append({"section_id": str(i), "title": title, "reason": "keyword_filter"})
            continue

        # Number the kept sections consecutively. Using the pre-filter index would
        # leave gaps wherever a section was dropped (1, 2, 4, 7, ...); the LLM stops
        # reading such a column as an identifier and answers with the clause number
        # from the title instead, which matches nothing downstream.
        sections.append({
            "section_id": str(len(sections) + 1),
            "title": title,
            "content": content,
        })

    return sections, excluded
