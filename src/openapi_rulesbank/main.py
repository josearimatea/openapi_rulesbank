# src/main.py

"""
Entry point for the OpenAPI Rules Bank extraction pipeline.

Runs the full LangGraph flow end-to-end:
    Reader → Planner → Extractor → Reflector → Validator → Builder

The extracted rules are saved as a JSON file to data/outputs/rules_bank/.

Usage (from src/):
    python main.py --doc /path/to/spec.md
    python main.py --doc /path/to/spec.md --aux /path/to/aux1.md /path/to/aux2.md

The pipeline consumes Markdown (.md) only. Convert the 3GPP .docx sources to
Markdown first with scripts/convert_docx_inputs.py (run once); the pipeline then
reads the generated .md from data/inputs/specs/md/.

Arguments:
    --doc          PATH   Path to the main 3GPP specification file (.md). Required.
    --target       NAME   OpenAPI YAML document to build rules for (e.g. ProvMnS).
                          Required. The Reader uses only this document's Annex A
                          subsection as format context.
    --aux          PATH…  The user's errata for this spec and service (optional):
                          drafting errors, contradictions settled, information the
                          spec does not give. Outranks the section text.
    --legacy-yaml  PATH   Optional previous-release OpenAPI YAML (e.g. a Rel-17
                          ProvMnS.yaml), background only: below the section text.
"""

import argparse
import os
import sys

from openapi_rulesbank.config import get_logger
from openapi_rulesbank.graph.rule_bank_flow import build_initial_state, get_compiled_graph

logger = get_logger(__name__)


def _parse_args() -> argparse.Namespace:
    # Defines --doc (required) and --aux (optional, multiple) CLI arguments
    parser = argparse.ArgumentParser(
        description="Run the OpenAPI Rules Bank extraction pipeline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py --doc spec.md --target <YamlName>\n"
            "  python main.py --doc spec.md --target <YamlName> --aux aux1.md\n"
            "  python main.py --doc spec.md --target <YamlName> --legacy-yaml old.yaml\n"
        ),
    )
    parser.add_argument(
        "--doc",
        required=True,
        metavar="PATH",
        help="Path to the main 3GPP specification file (.md).",
    )
    parser.add_argument(
        "--target",
        required=True,
        metavar="NAME",
        help="OpenAPI YAML document to build rules for, e.g. ProvMnS, PerfMnS. "
             "Selects which Annex A subsection is used as the target format.",
    )
    parser.add_argument(
        "--aux",
        nargs="*",
        default=[],
        metavar="PATH",
        help="User errata files for this spec and service (optional); they outrank the section text.",
    )
    parser.add_argument(
        "--legacy-yaml",
        default=None,
        metavar="PATH",
        help="Optional previous-release OpenAPI YAML file, background only (below the section text).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    # Resolve all paths to absolute so downstream nodes work regardless of cwd
    main_doc_path = os.path.abspath(args.doc)
    aux_doc_paths = [os.path.abspath(p) for p in args.aux]
    legacy_yaml_path = os.path.abspath(args.legacy_yaml) if args.legacy_yaml else ""

    # Fail early if any file is missing — avoids wasting LLM calls
    if not os.path.isfile(main_doc_path):
        logger.error(f"Document not found: {main_doc_path}")
        sys.exit(1)

    for p in aux_doc_paths:
        if not os.path.isfile(p):
            logger.error(f"Auxiliary document not found: {p}")
            sys.exit(1)

    if legacy_yaml_path and not os.path.isfile(legacy_yaml_path):
        logger.error(f"Legacy YAML not found: {legacy_yaml_path}")
        sys.exit(1)

    logger.info("Starting Rules Bank pipeline.")
    logger.info(f"  Document : {main_doc_path}")
    logger.info(f"  Target   : {args.target}")
    for p in aux_doc_paths:
        logger.info(f"  Auxiliary: {p}")
    if legacy_yaml_path:
        logger.info(f"  Legacy YAML: {legacy_yaml_path}")

    # Initial state passed into the LangGraph pipeline. build_initial_state()
    # centralizes the flow-control defaults so the CLI and external hosts (e.g.
    # the chatbot UI) start from an identical state. Fields written by nodes
    # (parsed_sections, extraction_plan, etc.) are populated as the graph runs.
    initial_state = build_initial_state(
        main_doc_path=main_doc_path,
        target_yaml=args.target,
        auxiliary_doc_paths=aux_doc_paths,
        legacy_yaml_path=legacy_yaml_path,
    )

    # Compile and run the full Reader→Planner→Extractor→Reflector→Validator→Builder graph
    pipeline = get_compiled_graph()

    try:
        result = pipeline.invoke(initial_state)
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        raise

    # Builder writes final_output_path into the state when it saves the JSON file
    output_path = result.get("final_output_path", "")
    if output_path:
        logger.info("Pipeline complete.")
        logger.info(f"  Rules bank saved to: {output_path}")
    else:
        logger.error("Pipeline finished but no output file was produced.")
        sys.exit(1)


if __name__ == "__main__":
    main()
