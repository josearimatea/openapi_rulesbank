# tests/unit/test_aux_doc_limit.py

"""
The user's errata reaches the pipeline whole — no external deps.

The Reader cuts each --aux file at AUX_DOC_MAX_CHARS (config/settings.py). Until
08/nov/2026 the cut was 2000, fixed in reader.py, and half of the errata was dropped
without a word. This test fails as soon as the errata outgrows the limit.
"""

from pathlib import Path

from openapi_rulesbank.config.settings import AUX_DOC_MAX_CHARS

ERRATA = Path(__file__).resolve().parents[2] / "data/inputs/auxiliary/user_errata_28532.md"


def test_the_limit_is_the_reviewed_value():
    assert AUX_DOC_MAX_CHARS == 16000


def test_the_errata_fits_whole():
    size = len(ERRATA.read_text(encoding="utf-8"))
    assert size <= AUX_DOC_MAX_CHARS, (
        f"{ERRATA.name} has {size} chars; the Reader keeps only {AUX_DOC_MAX_CHARS}"
    )
