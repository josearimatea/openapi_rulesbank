"""The field that keys a callback, from the definition of its delivery URI (Problems N.38a).

A notification-mapping clause writes the consumer's address as a URI placeholder that
is the WHOLE URI ("POST {notificationTarget}"), and the clause defining that placeholder
is elsewhere: "notificationTarget: URI of the notification target on the MnS consumer,
contained in the notification subscription, see notificationRecipientAddress defined in
clause 4.3.22.2 in TS 28.622". The callback key is '{request.body#/<field>}' with the
field that definition names, never the placeholder's own name. The mapping clause never
sees that definition, so the code finds it (deterministic: a pattern, a search, a row
cut out of a table), Phase 2 reads the field off it, and the code checks the field is
written there.

Everything here is pure (no LLM, no index): the search itself is in the extractor.
"""

import re

# "{X}" written as a whole URI: nothing of a path glued to it. "/{className}={id}",
# "{MnSRoot}/ProvMnS/..." and "/streams/{connectionId}" are path or server variables.
_WHOLE_URI = re.compile(r"(?<![/=\w])\{([A-Za-z][\w-]*)\}(?![/=\w])")
# A table border or an empty line closes a table row.
_BORDER = re.compile(r"^[\s|+:=-]*$")
# A heading line of a chunk ("##### 12.1.1.3.2.4.2 URI") and a clause number in the
# chunk's leading heading path ("12.1.1.3.2 Resource definitions › 12.1.1.3.2.4 ...").
_HEADING = re.compile(r"^#+\s+(\d+(?:\.[0-9A-Za-z]+)+)\b")
_CLAUSE = re.compile(r"\b(\d+(?:\.[0-9A-Za-z]+)+)\b")


def _unescape(text: str) -> str:
    """The markdown escapes of the converted spec removed: \\{ \\} \\" \\[ \\] ..."""
    return re.sub(r"\\([^\w\s])", r"\1", text)


def whole_uri_placeholders(text: str) -> list[str]:
    """The placeholders this text writes as a whole URI, in order of appearance."""
    seen: list[str] = []
    for name in _WHOLE_URI.findall(_unescape(text or "")):
        if name not in seen:
            seen.append(name)
    return seen


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" |"))


def definition_row(chunk: str, name: str) -> tuple[str, str] | None:
    """The table row of `chunk` that defines `name`, as (clause, definition text).

    A row is a line that starts with the bare name (no braces) followed by text,
    plus the lines below it that are indented further (the wrapped cells), up to
    an empty line, a border or the next row. None when the chunk has no such row
    (it only uses the placeholder, or mentions the name in prose).
    """
    lines = _unescape(chunk or "").splitlines()
    if not lines:
        return None
    found = _CLAUSE.findall(lines[0])
    clause = found[-1] if found else ""
    start = re.compile(rf"{re.escape(name)}(?![\w{{}}])\s+\S")
    for i, line in enumerate(lines):
        heading = _HEADING.match(line.strip())
        if heading:
            clause = heading.group(1)
            continue
        cell = line.strip().strip("|").strip()
        if not start.match(cell):
            continue
        indent = _indent(line)
        parts = [cell[len(name):]]
        for cont in lines[i + 1:]:
            if not cont.strip() or _BORDER.match(cont) or _indent(cont) <= indent:
                break
            parts.append(cont)
        text = " ".join(" ".join(parts).replace("|", " ").split())
        return clause, text
    return None


# A request-body field as these specifications name one: lowerCamelCase with at least
# one capital (notificationRecipientAddress, consumerReference). A plain word of the
# definition's prose ("subscription", "consumer") is not one. The price: a one-word
# field (e.g. "href") is refused and the key stays unresolved — the safe side.
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*$")


def _field_of(value: str) -> str:
    """The bare field of what Phase 2 wrote: a whole key '{request.body#/x}' -> 'x'."""
    value = (value or "").strip()
    m = re.search(r"#/([\w-]+)", value)
    return m.group(1) if m else value.strip("{}$ ")


def settle_callback_key(analysis, definitions: list[dict]) -> str:
    """Check Phase 2's callback key field against the definitions the code found.

    `analysis` has callback_anchor(_source) and callback_key_field/_source/_evidence;
    `definitions` are {name, clause, text}. Mutates analysis and returns a note for
    the log. The field is kept only when it is an identifier (_IDENTIFIER), is
    written, as a word, in a definition and is not the placeholder's own name; its
    evidence is then that definition.
    No callback here -> the key fields are cleared. No definition found -> cleared
    too (nothing to decide from; the section behaves as before this check).
    A callback with a definition that names no accepted field -> 'unresolved'.
    """
    is_callback = bool(analysis.callback_anchor or analysis.callback_anchor_source)
    proposed = _field_of(analysis.callback_key_field)
    analysis.callback_key_field = ""
    analysis.callback_key_source = ""
    analysis.callback_key_evidence = ""
    if not is_callback or not definitions:
        return "no callback" if not is_callback else "no placeholder definition found"
    evidence = "; ".join(f"clause {d['clause']}: \"{d['name']}: {d['text']}\""
                         for d in definitions)
    analysis.callback_key_evidence = evidence
    for d in definitions:
        if (proposed and proposed != d["name"] and _IDENTIFIER.match(proposed)
                and re.search(rf"(?<![\w]){re.escape(proposed)}(?![\w])", d["text"])):
            analysis.callback_key_field = proposed
            analysis.callback_key_source = "spec"
            analysis.callback_key_evidence = f"clause {d['clause']}: \"{d['name']}: {d['text']}\""
            return f"accepted {proposed!r}"
    analysis.callback_key_source = "unresolved"
    return (f"refused {proposed!r} (not written in the definition)" if proposed
            else "the definition names no field")
