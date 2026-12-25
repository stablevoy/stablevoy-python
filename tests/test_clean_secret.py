from __future__ import annotations

import pytest

from stablevoy.keys.clean_secret import clean_secret


@pytest.mark.parametrize("value", ["sk_live_abc", "sk_live_abc\n", "sk_live_abc\r\n", " \t sk_live_abc \t "])
def test_drops_spaces_and_line_breaks_around_a_key(value: str) -> None:
    assert clean_secret(value) == "sk_live_abc"


@pytest.mark.parametrize(
    "value", ["", " ", "\n", "\r\n\t", "sk_live\nabc", "sk_live abc", "sk_live_\u00e9", "\u00a0", "sk_live_\x00", "sk_live_\x7f"]
)
def test_refuses_what_no_key_looks_like(value: str) -> None:
    assert clean_secret(value) is None
