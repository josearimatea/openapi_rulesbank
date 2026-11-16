"""Do the presence conditions written in other clauses reach the type sections? (N.8)

Run 09/nov: PatchItem required [op, path, value] — value is absent for "remove", but
only the stage 2 text says so, naming it "nodeValue" (11.1.1.4a); Scope required
[scopeType, scopeLevel] — scopeLevel is absent with BASE_ONLY/BASE_ALL, but only the
ScopeType enumeration (a later clause) says so. Official Rel-18: [op, path] and no
required. Phase 1 now writes presence_queries for the M attributes of a type it
defines; the code searches this spec and hands the hits to the Extractor, Reflector
and Validator.

This runs the real extractor_node (pre-analysis + extraction) on the two type
sections, plus MoiChange as a control (its condition is in its own table: value
"Optional old value of the deleted resource"; official required
[notificationId, op, path]). It prints the queries, what they found and the
required rule the Extractor wrote. No Reflector/Validator: this checks that the
evidence arrives and what the Extractor makes of it.

    uv run python tests/investigation/provmns/test_presence_conditions.py
"""

import json

from openapi_rulesbank.config.llm_config import usage_tracker
# 28532-i20, the release the full runs use. The first run of this probe (13/nov)
# read the old default, 28532-i00, which has no changeMOIs clause: its results
# were void. The default is i20 since 16/nov.
from openapi_rulesbank.config.paths import TSPEC_DATA_TEST_FILE
from openapi_rulesbank.config.settings import TARGET_YAML
from openapi_rulesbank.nodes.contract_builder import contract_builder_node
from openapi_rulesbank.nodes.extractor import extractor_node
from openapi_rulesbank.nodes.reader import reader_node
from openapi_rulesbank.tools.rag_tools import drop_rules_collection, drop_target_spec_collection

AUX = ["data/inputs/auxiliary/user_errata_28532.md"]

SECTIONS = [
    ("12.1.1.4.1a.2", "Type Scope",     "Rel-18: no required (scopeLevel absent with BASE_ONLY/BASE_ALL)"),
    ("12.1.1.4.1a.4", "Type MoiChange", "Rel-18: [notificationId, op, path] (control: condition in its own table)"),
    ("12.1.1.4.1a.9", "Type PatchItem", "Rel-18: [op, path] (value absent for remove, stage 2 'nodeValue')"),
]
FOCUS = "Extract all concrete rules this section defines."


def main():
    r = reader_node({"main_doc_path": TSPEC_DATA_TEST_FILE,
                     "auxiliary_doc_paths": AUX, "target_yaml": TARGET_YAML})
    secs = r["parsed_sections"]
    cb = contract_builder_node({"parsed_sections": secs, "target_yaml": TARGET_YAML,
                                "main_doc_path": TSPEC_DATA_TEST_FILE,
                                "target_spec_number": r.get("target_spec_number", "")})
    spec_coll, rules_coll = cb["spec_collection_name"], cb.get("rules_collection_name", "")
    chosen = [(next(s for s in secs if s["title"].startswith(p + " ")), what, expected)
              for p, what, expected in SECTIONS]
    plan = {"sections_to_extract": [
        {"section_id": s["section_id"], "title": s["title"], "priority": "high",
         "extraction_focus": FOCUS, "notes": ""} for s, _, _ in chosen]}
    base = {**r, "service_contract": cb["service_contract"],
            "spec_collection_name": spec_coll, "rules_collection_name": rules_coll,
            "extraction_plan": plan, "validated_rules": [], "validated_rules_by_section": {}}
    carried = {"other_spec_ref_memory": {}, "cross_ref_facts": {}, "section_analysis_by_id": {}}

    try:
        for idx, (s, what, expected) in enumerate(chosen):
            sid = s["section_id"]
            print("=" * 78)
            print(f"[{sid}] {what} — {expected}")
            state = {**base, **carried, "current_section_idx": idx,
                     "section_iteration_count": 0, "validation_errors": [],
                     "section_reflection": [], "validator_section_reflection": [],
                     "missing_context": [], "retrieved_context": {}}
            ext = extractor_node(state)
            verdict = (ext.get("section_analysis_by_id", {}) or {}).get(sid, {})
            presence = verdict.get("presence_conditions", "")
            print(f"  presence conditions found: {'YES' if presence else 'NONE'}")
            if presence:
                print("  " + presence[:3000].replace("\n", "\n  "))
            for rule in ext.get("raw_rules", []) or []:
                m = rule.get("openapi_mapping", {}) or {}
                if m.get("openapi_field") == "required" or "required" in str(m.get("openapi_field")):
                    print(f"  REQUIRED RULE: {m.get('openapi_value')!r}")
                    print(f"    rule_text: {rule.get('rule_text', '')}")
            carried = {
                "other_spec_ref_memory": {**carried["other_spec_ref_memory"],
                                          **(ext.get("other_spec_ref_memory", {}) or {})},
                "cross_ref_facts": {**carried["cross_ref_facts"],
                                    **(ext.get("cross_ref_facts", {}) or {})},
                "section_analysis_by_id": {**carried["section_analysis_by_id"],
                                           **(ext.get("section_analysis_by_id", {}) or {})},
            }
    finally:
        drop_target_spec_collection(spec_coll)
        if rules_coll:
            drop_rules_collection(rules_coll)
    print("=" * 78)
    print(json.dumps(usage_tracker.summary() if hasattr(usage_tracker, "summary") else {}, default=str)[:400])


if __name__ == "__main__":
    main()
