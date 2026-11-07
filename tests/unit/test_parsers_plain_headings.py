# tests/unit/test_parsers_plain_headings.py

"""
Unit tests for clause headings the source left as plain text — no external deps.

A clause title written as a paragraph line ("12.1.1.4.1a.10 Type X") must become a
section of its own, and nothing else may: not a paragraph, not a table-of-contents
entry repeating a real heading.
"""

from openapi_rulesbank.utils.parsers import _promote_plain_clause_headings, parse_sections

DOC = """## 1.1 Parent

###### 1.1.9 Type A

text a

1.1.10 Type B

text b
"""


def test_a_plain_clause_title_becomes_a_section():
    kept, _ = parse_sections(DOC)
    titles = [s["title"] for s in kept]
    assert "1.1.10 Type B" in titles
    b = next(s for s in kept if s["title"] == "1.1.10 Type B")
    assert "text b" in b["content"]
    a = next(s for s in kept if s["title"] == "1.1.9 Type A")
    assert "text b" not in a["content"]


def test_it_takes_its_sibling_level():
    assert "\n###### 1.1.10 Type B\n" in _promote_plain_clause_headings(DOC)


def test_a_table_of_contents_line_is_left_alone():
    toc = "## 1.1 Parent\n\n1.1 Parent [3](#parent)\n\n1.1 Parent\n\n"
    assert _promote_plain_clause_headings(toc) == toc


def test_a_line_inside_a_paragraph_is_left_alone():
    text = "## 1.1 Parent\n\nSee clause\n1.1.2 Type C for details.\n"
    assert _promote_plain_clause_headings(text) == text


def test_a_number_with_no_known_sibling_or_parent_is_left_alone():
    text = "## 1.1 Parent\n\n7.4.2 Something\n\n"
    assert _promote_plain_clause_headings(text) == text
