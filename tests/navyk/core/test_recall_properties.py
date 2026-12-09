# SPDX-License-Identifier: MIT
"""Whatever text a session or a query holds, the recall rules do not raise."""

from hypothesis import given
from hypothesis import strategies as st

from navyk.core.recall import make_snippet, match_expression, strip_marks, terms_of
from navyk.core.recall_guard import check_snippet
from navyk.core.redact import compile_redactor
from navyk.core.result import Ok
from tests.fakes.properties import PROPERTY
from tests.fakes.world import load_settings

_TEXT = st.text(max_size=300)


@PROPERTY
@given(_TEXT)
def test_terms_are_words_that_cannot_break_out_of_a_quoted_phrase(text: str) -> None:
    terms = terms_of(text, 12)
    assert len(terms) <= 12
    assert all(t and '"' not in t and not t.isspace() for t in terms)
    assert match_expression(terms).count('"') == 2 * len(terms)


@PROPERTY
@given(_TEXT, st.lists(_TEXT, max_size=4), st.integers(min_value=1, max_value=60))
def test_snippets_and_the_guard_never_raise(text: str, raw_terms: list[str], words: int) -> None:
    terms = tuple(t for raw in raw_terms for t in terms_of(raw, 3))
    snippet = make_snippet(text, terms, words)
    assert strip_marks(snippet) is not None
    assert check_snippet(snippet, ()).withheld in (True, False)


@PROPERTY
@given(_TEXT)
def test_redaction_never_raises_and_is_idempotent(text: str) -> None:
    redactor = compile_redactor(
        load_settings().words("recall.redact_patterns"),
        load_settings().string("recall.redaction_mark"),
    )
    assert isinstance(redactor, Ok)
    once = redactor.value.apply(text)
    assert redactor.value.apply(once) == once
