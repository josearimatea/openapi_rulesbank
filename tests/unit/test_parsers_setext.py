# tests/unit/test_parsers_setext.py

"""
Unit tests for parse_sections() heading handling — no external deps.

Every heading level is a section of its own, ATX ('# ', '## ', '### ' ...) and setext
('Title\\n====' / 'Title\\n----'), so .md produced by either old (setext) or new (ATX)
pandoc parses the same way. The cut is qdrant_3gpp_rag's split_sections.
"""

from openapi_rulesbank.utils.parsers import parse_sections


def test_atx_headings_no_regression():
    md = "## Intro\nfoo bar baz\n\n## Scope\nhello world\n"
    kept, _ = parse_sections(md)
    assert [s["title"] for s in kept] == ["Intro", "Scope"]


def test_setext_level2_headings_recognized():
    md = "Intro\n-----\nfoo bar baz\n\nDefinitions\n------\nmore text here\n"
    kept, _ = parse_sections(md)
    assert [s["title"] for s in kept] == ["Intro", "Definitions"]


def test_level1_heading_is_its_own_section():
    # A level-1 heading used to be no split point: its text fell into the section
    # before it ("12 Management services -- Stage 3" inside clause 11.6.2).
    md = "## 11.6.2 Last\nlast body\n\n# 12 Next\nnext body\n\n## 12.1 Child\nchild body\n"
    kept, _ = parse_sections(md)
    assert [s["title"] for s in kept] == ["11.6.2 Last", "12 Next", "12.1 Child"]
    assert kept[0]["content"] == "last body"
    assert kept[1]["content"] == "next body"


def test_setext_level1_is_its_own_section():
    md = "Title\n=====\nbig title body here\n\nSub\n---\nsection body here\n"
    kept, _ = parse_sections(md)
    assert [s["title"] for s in kept] == ["Title", "Sub"]
    assert kept[0]["content"] == "big title body here"
    assert kept[1]["content"] == "section body here"


def test_deeper_headings_leave_no_marker_behind():
    md = "## 1 Resources\nbody a\n\n#### 1.1 Resource structure\nbody b\n"
    kept, _ = parse_sections(md)
    assert kept[0]["content"] == "body a"


def test_pandoc_attributes_are_removed_from_the_title():
    md = "## 1.1 HTTP PUT {#http-put .H6}\nbody\n"
    kept, _ = parse_sections(md)
    assert kept[0]["title"] == "1.1 HTTP PUT"


def test_text_before_the_first_heading_is_front_matter():
    md = "cover page\n\n## 1 Scope\nbody\n"
    kept, excluded = parse_sections(md)
    assert [s["title"] for s in kept] == ["1 Scope"]
    assert excluded[0]["reason"] == "front_matter"
