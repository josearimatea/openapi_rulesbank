# tests/unit/test_parsers_plain_headings.py

"""
Unit tests for clause headings the source left as plain text — no external deps.

A clause title written as a paragraph line ("12.1.1.4.1a.10 Type X") must become a
section of its own, and nothing else may: not a paragraph, not a table-of-contents
entry, not a number that does not continue the clause in progress. The rule is
qdrant_3gpp_rag's (split_sections, unstyled_titles=True); these tests pin that
parse_sections uses it.
"""

from openapi_rulesbank.utils.parsers import parse_sections

DOC = """## 1.1 Parent

###### 1.1.9 Type A

text a

1.1.10 Type B

text b
"""


def _titles(md: str) -> list[str]:
    kept, _ = parse_sections(md)
    return [s["title"] for s in kept]


def test_a_plain_clause_title_becomes_a_section():
    kept, _ = parse_sections(DOC)
    assert "1.1.10 Type B" in [s["title"] for s in kept]
    b = next(s for s in kept if s["title"] == "1.1.10 Type B")
    assert "text b" in b["content"]
    a = next(s for s in kept if s["title"] == "1.1.9 Type A")
    assert "text b" not in a["content"]


def test_a_lettered_clause_continues_the_numbering():
    md = "## 1.1 Parent\n\n### 1.1.1 Type A\n\ntext a\n\n1.1.1a Type B\n\ntext b\n"
    assert "1.1.1a Type B" in _titles(md)


def test_a_table_of_contents_line_is_left_alone():
    md = "## 1.1 Parent\n\n1.1 Parent [3](#parent)\n\ntext\n"
    assert _titles(md) == ["1.1 Parent"]


def test_a_line_inside_a_paragraph_is_left_alone():
    md = "## 1.1 Parent\n\nSee clause\n1.1.2 Type C for details.\n"
    assert _titles(md) == ["1.1 Parent"]


def test_a_sentence_alone_in_its_paragraph_is_left_alone():
    md = "## 1.1 Parent\n\n1.1.1 Spurious responses are applicable.\n\ntext\n"
    assert _titles(md) == ["1.1 Parent"]


def test_a_number_that_does_not_continue_the_numbering_is_left_alone():
    md = "## 1.1 Parent\n\n7.4.2 Something\n\ntext\n"
    assert _titles(md) == ["1.1 Parent"]
