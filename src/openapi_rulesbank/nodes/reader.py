# src/nodes/reader.py

"""
Reader Node: loads all source documents and populates the shared state
with filtered sections ready for the Planner and Extractor nodes.

No LLM call. No RAG. Purely deterministic text loading and filtering.

HOW IT WORKS:
    1. Loads the main 3GPP document from a local file path.
    2. Splits the document into sections using utils.parsers.parse_sections(),
       which cuts on every heading (qdrant_3gpp_rag's split_sections) and optionally
       filters sections by keywords
       (see FILTER_SYMBOLIC_TITLES and FILTER_BY_KEYWORDS in settings.py).
    3. Loads each --aux file (the user's errata), cut at AUX_DOC_MAX_CHARS, and
       joins them into helper_context — the errata and nothing else. If a
       legacy_yaml_path is provided, that previous-release YAML goes to its own
       field, legacy_yaml_context (it ranks below the section text; the errata
       ranks above it).
       The rules are built from the spec sections only; the document's Annex A
       (the embedded target YAML) is deliberately NOT used as context.
    4. Reads the local OpenAPI specification snapshot from
       data/references/openapi_reference/ via tools.document_tools.load_openapi_reference().

State reads:
    main_doc_path        (str)       — local file path to the main 3GPP spec
    auxiliary_doc_paths  (list[str]) — local file paths to auxiliary 3GPP specs
                                       (empty list if none provided)
    target_yaml          (str)       — OpenAPI document to build rules for
                                       (e.g. "ProvMnS"); defaults to TARGET_YAML
    legacy_yaml_path     (str)       — optional previous-release YAML path
                                       (empty string if not provided)

State writes:
    parsed_sections           (list[dict]) — relevant sections from the main doc.
                                             Each dict: {section_id, title, content}.
                                             Only sections with OpenAPI keywords are kept.
    helper_context            (str)        — the user's errata (--aux), concatenated.
                                             Highest precedence in every prompt.
    legacy_yaml_context       (str)        — previous-release YAML (--legacy-yaml),
                                             background only; "" if none.
    openapi_reference_context (str)        — full text of the local OpenAPI spec snapshot.
                                             Used by Planner as overview reference.
                                             Empty string if data/references/openapi_reference/
                                             is missing or empty.
"""

from openapi_rulesbank.config import get_logger
from openapi_rulesbank.config.settings import (
    AUX_DOC_MAX_CHARS,
    LEGACY_YAML_MAX_CHARS,
    TARGET_YAML,
)
from openapi_rulesbank.graph.state import RuleBankState
from openapi_rulesbank.tools.document_tools import load_markdown, load_openapi_reference
from openapi_rulesbank.tools.rag_tools import target_spec_number
from openapi_rulesbank.utils.parsers import design_rule_specs, parse_sections

logger = get_logger(__name__)


def reader_node(state: RuleBankState) -> dict:
    """Loads, splits, and filters all source documents into the state."""
    logger.info("Reader Node started.")

    # --- Main 3GPP document ---
    # Reads from state["main_doc_path"], set by main.py before the graph runs.
    main_doc = state["main_doc_path"]
    raw_main = load_markdown(main_doc)

    # parse_sections() cuts by headings (qdrant_3gpp_rag's split_sections) and filters
    # sections (see parsers.py).
    # Returns both the kept sections and those excluded by the reader-level filters.
    parsed_sections, excluded_sections_reader = parse_sections(raw_main)

    # Deterministic accounting: total = kept + excluded (verified here, carried to Builder)
    sections_total = len(parsed_sections) + len(excluded_sections_reader)
    assert sections_total > 0, "Document produced no sections after splitting."
    logger.info(
        f"Reader sections: {sections_total} total = "
        f"{len(parsed_sections)} for planner + "
        f"{len(excluded_sections_reader)} excluded by reader"
    )

    # --- Auxiliary documents (--aux: e.g. the user's errata) ---
    # Each one is cut at AUX_DOC_MAX_CHARS (settings.py) so a large file cannot
    # flood the downstream prompts. The limit and every file's size are logged,
    # and a cut is a warning: a silent cut drops corrections the user gave.
    # All docs are joined into a single string separated by a divider.
    helper_parts = []
    for path in state.get("auxiliary_doc_paths", []):
        text = load_markdown(path)
        if len(text) > AUX_DOC_MAX_CHARS:
            logger.warning(
                f"Auxiliary doc '{path}' has {len(text)} chars; cut at "
                f"AUX_DOC_MAX_CHARS={AUX_DOC_MAX_CHARS} — the rest is NOT used."
            )
        else:
            logger.info(
                f"Auxiliary doc '{path}': {len(text)} chars, used whole "
                f"(AUX_DOC_MAX_CHARS={AUX_DOC_MAX_CHARS})."
            )
        helper_parts.append(text[:AUX_DOC_MAX_CHARS])
    logger.debug(f"Loaded {len(helper_parts)} auxiliary document(s).")

    # The target YAML name (main.py --target, defaulting to settings.TARGET_YAML)
    # is kept as a label for the legacy YAML and downstream metadata. The rules
    # are built from the spec sections only — the document's Annex A (the embedded
    # target YAML) is deliberately not injected as context.
    target_yaml = state.get("target_yaml") or TARGET_YAML

    # helper_context holds ONLY the user's errata: it outranks the section text in
    # every prompt (prompts/user_context.py), so nothing of lower rank may ride in it.
    helper_context = "\n\n---\n\n".join(helper_parts)

    # --- Legacy OpenAPI YAML (optional, previous release) ---
    # When a legacy YAML path is provided (main.py --legacy-yaml), load it as
    # background for building the rules (e.g. a Rel-17 YAML when targeting
    # Rel-18). Kept in its own field: it ranks BELOW the section text, unlike the
    # errata, so the two must never share a block.
    legacy_yaml_context = ""
    legacy_yaml_path = state.get("legacy_yaml_path", "")
    if legacy_yaml_path:
        legacy_yaml = load_markdown(legacy_yaml_path)[:LEGACY_YAML_MAX_CHARS]
        legacy_yaml_context = (
            f"Legacy OpenAPI YAML for reference ({target_yaml}):\n" + legacy_yaml
        )
        logger.info(
            f"Loaded legacy YAML from '{legacy_yaml_path}' into legacy_yaml_context "
            f"({len(legacy_yaml)} chars)."
        )

    # --- Annex text, kept ONLY to resolve external $ref filenames ---
    # The embedded OpenAPI annex was excluded from extraction (see parse_sections),
    # but its text is the one place the document itself spells out the YAML file an
    # imported type lives in (e.g. 'TS28623_ComDefs.yaml'). It is carried here as a
    # separate field, consulted only by the filename-resolution cascade, never fed
    # to the Planner or the extraction prompts. Empty when the document has no such
    # annex (a new release before its YAML exists) — the cascade then skips it.
    annex_text = "\n\n".join(
        s.get("content", "") for s in excluded_sections_reader
        if s.get("reason") == "openapi_annex" and s.get("content")
    )
    if annex_text:
        logger.info(f"Reader: kept {len(annex_text)} chars of annex text for "
                    f"external-$ref filename resolution only.")

    # --- Local OpenAPI spec snapshot ---
    # load_openapi_reference_context() reads from OPENAPI_REFERENCE_DIR using discover_specs().
    # Returns "" with a warning if the directory is missing or empty — in that case
    # the pipeline continues without OpenAPI context (guard is inside the function).
    openapi_reference_context = load_openapi_reference()

    # --- Design-rule specs of the solution set (Problems N.30) ---
    rule_specs = design_rule_specs(parsed_sections)
    logger.info("Reader: design-rule specs in the References clause: "
                + (", ".join(f"{r['spec']} ({r['title'][:60]})" for r in rule_specs)
                   or "none"))

    logger.info("Reader Node complete.")

    # Return only the fields this node is responsible for writing.
    # LangGraph merges these into the full shared state automatically.
    return {
        "parsed_sections":          parsed_sections,
        "excluded_sections_reader": excluded_sections_reader,
        "helper_context":           helper_context,
        "legacy_yaml_context":      legacy_yaml_context,
        "annex_text":               annex_text,
        "design_rule_specs":        rule_specs,
        "target_spec_number":       target_spec_number(main_doc),
        "openapi_reference_context": openapi_reference_context,
    }
