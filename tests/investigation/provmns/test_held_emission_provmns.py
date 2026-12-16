"""Where do the held rules go when the section that settles their types emits them? (N.6)

In the full ProvMnS run of 02/nov, section 184 (12.1.1.4.1 General) emitted 40 held
rules at once, the Validator rejected 27 and 18 addresses left the bank. Runs the
clauses that wrote those rules, and the one that emits them, through the REAL graph
(Extractor -> Reflector -> Validator -> Builder, retries and final review included),
Planner bypassed. Run it with LOG_LEVEL=DEBUG (the .env default): the diagnostic report
keeps each rejected rule and the whole reason.

The memory of types reaches 184 as in the full run only in part, because the sections
between are not here. This shows the mechanism; the coverage number is the full run's.

    uv run python tests/investigation/provmns/test_held_emission_provmns.py \
        > data/outputs/diagnostic/held_emission_provmns_<date>.log 2>&1

Pass section title prefixes to run only those, e.g. "12.1.1.4.1 General".
"""

import sys
from collections import Counter

from openapi_rulesbank.config.llm_config import usage_tracker
from openapi_rulesbank.graph.rule_bank_flow import _build_graph, build_initial_state
from openapi_rulesbank.nodes.contract_builder import contract_builder_node
from openapi_rulesbank.nodes.reader import reader_node
from openapi_rulesbank.utils.diagnostic import _diagnostic
from openapi_rulesbank.utils.pending_refs import apply_to_bank
from openapi_rulesbank.config.paths import TSPEC_DATA_TEST_FILE

DOC = TSPEC_DATA_TEST_FILE
TARGET = "ProvMnS"
# The user's auxiliary input since 07/nov/2026: the spec's drafting errors, corrected.
AUX = ["data/inputs/auxiliary/user_errata_28532.md"]
PREFIXES = [
    "12.1.1.1.1 Introduction",
    "12.1.1.1.2 Operation createMOI",
    "12.1.1.1.3 Operation getMOIAttributes",
    "12.1.1.1.4.1 Mapping to HTTP PUT",
    "12.1.1.1.4.2 Mapping to HTTP PATCH",
    "12.1.1.1.5 Operation deleteMOI",
    "12.1.1.1.8 Operation changeMOIs",
    "12.1.1.2.1 Introduction",
    "12.1.1.3.2.1.3.1 HTTP PUT",
    "12.1.1.3.2.1.3.2 HTTP GET",
    "12.1.1.3.2.1.3.3 HTTP PATCH",
    "12.1.1.3.2.1.3.4 HTTP DELETE",
    "12.1.1.3.2.4.3.1 POST",
    "12.1.1.4.1 General",
]


def _address(rule: dict) -> tuple:
    m = rule.get("openapi_mapping", {}) or {}
    return m.get("openapi_object", ""), m.get("openapi_field", "")


def main():
    state = build_initial_state(main_doc_path=DOC, target_yaml=TARGET, auxiliary_doc_paths=AUX)
    state.update(reader_node(state))
    state.update(contract_builder_node(state))
    secs = state["parsed_sections"]
    chosen = [next(s for s in secs if s["title"].startswith(p))
              for p in (sys.argv[1:] or PREFIXES)]
    state["extraction_plan"] = {"sections_to_extract": [
        {"section_id": s["section_id"], "title": s["title"], "priority": "high",
         "extraction_focus": "Extract all concrete rules this section defines.",
         "notes": ""} for s in chosen]}
    state["current_section_idx"] = 0

    graph = _build_graph("extractor")
    result = graph.invoke(state, config={"recursion_limit": 500})

    # The bank as the Builder writes it: the accepted completions applied.
    final, never = apply_to_bank(result.get("validated_rules", []),
                                 result.get("other_spec_ref_memory") or {}, finished=True)
    in_bank = {_address(r) for r in final}
    held = {
        k: e for k, e in (result.get("other_spec_ref_memory") or {}).items()
        if e.get("awaiting_completion")
    }
    print("\n" + "=" * 78)
    print("RULES WITH A PENDING $ref, BY WHERE THEY ENDED")
    wrote, lost = 0, set()
    for type_name, entry in held.items():
        for p in entry["awaiting_completion"]:
            wrote += 1
            addr = _address(p.get("rule", {}))
            status = "in bank" if addr in in_bank else "LOST"
            if addr not in in_bank:
                lost.add(addr)
            done = p.get("completed_in") or (
                f"refused {p['completion_failed_in']}" if p.get("completion_failed_in") else "open")
            print(f"  {status:8} {type_name:22} from {p.get('section_id'):>4} -> "
                  f"{done:>12} | {addr[0]} | {addr[1]}")
    print(f"\n{wrote} waiting entr(ies); {len(lost)} address(es) not in the bank.")

    print("\nVERDICTS OF EVERY ATTEMPT")
    if _diagnostic is None:
        print("  Diagnostic off: run with LOG_LEVEL=DEBUG.")
    else:
        for it in _diagnostic.iterations:
            rules = it["rules"]
            sid = rules[0]["section_id"] if rules else "?"
            count = Counter(
                "passed" if r["validator"]["passed"]
                else "skipped" if r["validator"]["skipped"]
                else r["validator"]["error_type"]
                for r in rules
            )
            print(f"  [{sid}] attempt {it['iteration']}: {dict(count)}")
        print(f"  Report: {_diagnostic.path}")

    print("\nFINAL RULES")
    for r in final:
        m = r["openapi_mapping"]
        ok = "OK" if r.get("validation_passed", True) else "XX"
        print(f"  {ok} [{r.get('section_id')}] {r['rule_type']:15} "
              f"{m['openapi_object'][:58]:58} {m['openapi_field'][:32]:32} "
              f"{str(m['openapi_value'])[:50]}")
    print(f"\nNEVER COMPLETED: {never}")

    u = usage_tracker.as_dict()
    print(f"\nUSAGE — {u['llm_calls']} call(s), {u['total_tokens']} tokens, "
          f"US$ {u['cost_usd']:.4f}")


if __name__ == "__main__":
    main()
