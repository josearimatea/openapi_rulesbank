# src/utils/diagnostic.py

"""
Diagnostic collector for pipeline inspection.

Activated by LOG_LEVEL=DEBUG (DIAGNOSTIC_MODE in config/settings.py).
Saves a detailed JSON report of every iteration alongside the rules bank output.

The report shows, for each iteration:
  - Counts: total reflected, validated, errors, error_rate
  - Per-rule breakdown: the whole rule, the Reflector's signals and the Validator's
    outcome. Nothing is cut: a rejected rule exists only here.
  - Section-level missing-rules feedback

Usage:
  - DiagnosticCollector is instantiated as a module-level singleton in
    validator_node (once per process, only when DIAGNOSTIC_MODE=True).
  - record_iteration() is called at the end of each validator_node run.
  - save() is called by builder_node after each section, always on the same file,
    so a run that stops halfway keeps what it had.
"""

import json
import os
from collections import Counter, defaultdict
from datetime import datetime

from openapi_rulesbank.config.paths import diagnostic_dir_for
from openapi_rulesbank.config.settings import DIAGNOSTIC_MODE


def _rule_identity(rule: dict) -> tuple:
    """What tells one rule from another in a section: the whole rule. Fewer fields
    would mix the media types of one request body, or copies with different texts."""
    mapping = rule.get("openapi_mapping", {}) or {}
    return (
        rule.get("section_id", ""),
        rule.get("rule_type", ""),
        rule.get("source_name", ""),
        rule.get("rule_text", ""),
        mapping.get("openapi_object", ""),
        mapping.get("openapi_field", ""),
        str(mapping.get("openapi_value", "")),
    )


class DiagnosticCollector:
    """Collects per-iteration validation telemetry for offline inspection."""

    def __init__(self):
        self.iterations: list[dict] = []
        self.path: str = ""

    def record_iteration(
        self,
        iteration_num:                  int,
        reflected_rules:                list[dict],
        validation_errors:              list[dict],
        validated_rules:                list[dict],
        section_feedback:               list[dict],
        reflector_section_reflection:   list[dict],
        validator_section_reflection:   list[dict],
        error_rate:                     float,
    ) -> None:
        """
        Records a snapshot of one Validator run.

        Args:
            iteration_num                : section_iteration_count for this attempt
            reflected_rules              : rules entering the Validator this iteration
            validation_errors            : rules that failed (ValidationError dicts)
            validated_rules              : rules that passed (ValidatedRule dicts)
            section_feedback             : unused legacy field (always [])
            reflector_section_reflection : Reflector Fase 2 missing-rules analysis (input to Validator)
            validator_section_reflection : Validator final missing-rules decision (output to Extractor)
            error_rate                   : fraction of reflected_rules that failed
        """
        # Identical copies of a rule can get different verdicts, so each key holds a
        # list and each copy takes one entry.
        errors_by_key: dict[tuple, list[dict]] = defaultdict(list)
        for err in validation_errors:
            errors_by_key[_rule_identity(err.get("rule", {}))].append(err)
        validated_count = Counter(_rule_identity(r) for r in validated_rules)

        rules_detail = []
        for rule in reflected_rules:
            key = _rule_identity(rule)
            err = errors_by_key[key].pop(0) if errors_by_key[key] else None
            passed = err is None and validated_count[key] > 0
            if passed:
                validated_count[key] -= 1
            rules_detail.append({
                "section_id":      rule.get("section_id"),
                "rule_type":       rule.get("rule_type"),
                "source_name":     rule.get("source_name"),
                "openapi_mapping": rule.get("openapi_mapping", {}),
                "rule_text":       rule.get("rule_text", ""),
                "reflector": {
                    "score":              rule.get("reflector_score"),
                    "flagged":            rule.get("reflection_flagged"),
                    "reasoning":          rule.get("reflection_reasoning", ""),
                    "rag_context":        rule.get("reflection_rag_context", ""),
                    "split_suggestion":   rule.get("split_suggestion", ""),
                    "discard_suggestion": rule.get("discard_suggestion", False),
                },
                "validator": {
                    # Not passed and no error: the Validator skipped the rule (already
                    # discarded, or already validated on an earlier attempt).
                    "passed":      passed,
                    "skipped":     err is None and not passed,
                    "error_type":  err.get("error_type")  if err else None,
                    "stage":       err.get("stage")        if err else None,
                    "instruction": err.get("instruction")  if err else None,
                },
            })

        self.iterations.append({
            "iteration":                    iteration_num,
            "total_reflected":              len(reflected_rules),
            "total_validated":              len(validated_rules),
            "total_errors":                 len(validation_errors),
            "error_rate":                   round(error_rate, 4),
            "reflector_section_reflection": reflector_section_reflection,
            "validator_section_reflection": validator_section_reflection,
            "rules":                        rules_detail,
        })

    def save(self, doc_stem: str, service_name: str = "") -> str:
        """
        Writes the collected diagnostic report to disk.

        Args:
            doc_stem     : base name of the source document (without extension),
                           used to name the output file.
            service_name : target Management Service; when given, the report goes
                           to that service's subdirectory so runs for different
                           MnS stay separate.

        Returns:
            Absolute path to the written JSON file.
        """
        if not self.path:
            out_dir = diagnostic_dir_for(service_name)
            os.makedirs(out_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.path = os.path.join(out_dir, f"diagnostic_{doc_stem}_{timestamp}.json")
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"iterations": self.iterations}, f, ensure_ascii=False, indent=2)
        return self.path


# ---------------------------------------------------------------------------
# Module-level singleton — created once per process when DIAGNOSTIC_MODE=True.
# Both validator_node (record_iteration) and builder_node (save) import this.
# ---------------------------------------------------------------------------
_diagnostic: "DiagnosticCollector | None" = DiagnosticCollector() if DIAGNOSTIC_MODE else None
