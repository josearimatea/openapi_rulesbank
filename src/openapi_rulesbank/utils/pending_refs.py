# src/utils/pending_refs.py

"""
Rules created with a pending $ref target, and their completion.

A rule whose $ref points at a type no section has settled yet is created and judged
in its own section. Once validated, it is registered under each of those types in
the type memory (other_spec_ref_memory[type]["awaiting_completion"]). The section
that settles a type completes the $ref by code; the Reflector checks the completion,
the Validator only when the Reflector doubts it, and the entry is marked:

    {"key": [...], "rule": {...validated...}, "types": ["Resource"],
     "section_id": "172", "section_title": "...",
     "completed_in": "", "completed_mapping": {}, "completed_types": [],
     "completion_failed_in": "", "failure_reason": ""}

validated_rules only accumulates, so the validated rule is never edited in the state:
the Builder applies the completion when it writes the bank.

Functions:
    pending_key(rule)                      — what tells one rule from another
    register_awaiting(...)                 — a validated pending rule starts waiting
    mark_awaiting(...)                     — record a completion or its refusal
    latest_form(memory, key, rule)         — the rule with the completions made so far
    format_settled(completes)              — the facts a completion was built from
    apply_to_bank(rules, memory, finished) — the rules as they go into the bank
"""

import copy


def pending_key(rule: dict) -> list:
    """The rule's section, type, source name, address and value.

    The value is part of it: the media types of one request body share the object
    and the field, and only the value tells them apart.
    """
    mapping = rule.get("openapi_mapping", {}) or {}
    return [
        rule.get("section_id", ""),
        rule.get("rule_type", ""),
        rule.get("source_name", ""),
        mapping.get("openapi_object", ""),
        mapping.get("openapi_field", ""),
        str(mapping.get("openapi_value", "")),
    ]


def discarded_key(entry: dict) -> tuple:
    """The identity of a discarded rule, for "skip: previously discarded" (Problems N.40b).

    The whole pending_key — address AND value — with the section taken from the
    error entry when the rule lacks it. Only the SAME rule is skipped: a rule at the
    same address with another value is the correction the retry asked for, and must
    be validated (run 16/nov, 209: required [moiChanges] came back right and was
    skipped because the discarded [notificationId, ..., moiChanges] had the same
    section, type, source name and field).
    """
    rule = entry.get("rule", {}) or {}
    key = pending_key(rule)
    key[0] = entry.get("section_id", "") or key[0]
    return tuple(key)


def _entry(memory: dict, updates: dict, type_name: str) -> dict:
    return copy.deepcopy(updates.get(type_name) or memory.get(type_name)
                         or {"spec": "", "file": "", "origin": "unknown"})


def register_awaiting(memory: dict, updates: dict, rule: dict, types: list[str]) -> None:
    """Register a validated rule under each type its $ref waits for.

    memory is the type memory as the node received it; updates collects what the node
    returns for it (the reducer merges per type, so each entry goes back whole).
    """
    key = pending_key(rule)
    for t in types:
        entry = _entry(memory, updates, t)
        waiting = entry.get("awaiting_completion", []) or []
        if not any(w.get("key") == key for w in waiting):
            waiting.append({
                "key": key, "rule": copy.deepcopy(rule), "types": list(types),
                "section_id": rule.get("section_id", ""),
                "section_title": rule.get("section_title", ""),
                "completed_in": "", "completed_mapping": {}, "completed_types": [],
                "completion_failed_in": "", "failure_reason": "",
            })
        entry["awaiting_completion"] = waiting
        updates[t] = entry


def mark_awaiting(memory: dict, updates: dict, key: list, types: list[str], **fields) -> None:
    """Set fields on the entries of one rule under the given types."""
    for t in types:
        entry = _entry(memory, updates, t)
        for w in entry.get("awaiting_completion", []) or []:
            if w.get("key") == key:
                w.update(copy.deepcopy(fields))
        updates[t] = entry


def _entries_by_key(memory: dict) -> dict[tuple, list[dict]]:
    by_key: dict[tuple, list[dict]] = {}
    for entry in (memory or {}).values():
        for w in (entry or {}).get("awaiting_completion", []) or []:
            by_key.setdefault(tuple(w.get("key", [])), []).append(w)
    return by_key


def latest_form(memory: dict, key: list, rule: dict) -> dict:
    """The rule with the completions made so far. A rule waiting for two types may
    have one completed in an earlier section; the next completion starts from it."""
    done = [w for w in _entries_by_key(memory).get(tuple(key), []) if w.get("completed_in")]
    if not done:
        return copy.deepcopy(rule)
    last = max(done, key=lambda w: len(w.get("completed_types", []) or []))
    r = copy.deepcopy(rule)
    r["openapi_mapping"] = {**(r.get("openapi_mapping") or {}),
                            **copy.deepcopy(last.get("completed_mapping") or {})}
    return r


def apply_to_bank(rules: list[dict], memory: dict, finished: bool) -> tuple[list[dict], list[dict]]:
    """The rules as they go into the bank, and the ones whose $ref was never completed.

    A completion that was accepted replaces the rule's openapi_value and references.
    A refused one, and — once the run is finished — a type no section settled, leave
    the rule as validated, with a note saying why its $ref target stayed as written.
    """
    by_key = _entries_by_key(memory)
    out: list[dict] = []
    never: list[dict] = []
    for rule in rules:
        entries = by_key.get(tuple(pending_key(rule)))
        if not entries:
            out.append(rule)
            continue
        r = latest_form(memory, pending_key(rule), rule)
        completed = {t for w in entries if w.get("completed_in")
                     for t in (w.get("completed_types") or [])}
        notes = []
        for w in entries:
            for t in w.get("types", []) or []:
                if t in completed:
                    continue
                if w.get("completion_failed_in"):
                    notes.append(
                        f"$ref to {t!r} not completed: the completion in section "
                        f"{w['completion_failed_in']} was refused — {w.get('failure_reason', '')}"
                    )
                elif finished:
                    notes.append(
                        f"$ref to {t!r} not completed: no section stated whether {t!r} is "
                        "local or imported; the $ref target was left as written."
                    )
        notes = list(dict.fromkeys(notes))
        if notes:
            r["validation_notes"] = " | ".join(
                [n for n in [r.get("validation_notes", "")] if n] + notes)
            mapping = r.get("openapi_mapping", {}) or {}
            never.append({
                "section_id": r.get("section_id", ""), "rule_type": r.get("rule_type", ""),
                "source_name": r.get("source_name", ""),
                "openapi_object": mapping.get("openapi_object", ""),
                "openapi_field": mapping.get("openapi_field", ""),
                "reason": " | ".join(notes),
            })
        out.append(r)
    return out, never


def format_settled(completes: dict) -> str:
    """The facts a completion was built from, one type per entry."""
    return "; ".join(
        f"{t} -> {v['name']} {v['origin'].upper()}"
        + (f" in {v['file']}" if v.get("file") else "")
        for t, v in (completes.get("settled") or {}).items()
    ) or "None"
