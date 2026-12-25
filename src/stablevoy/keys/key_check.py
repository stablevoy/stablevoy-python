from __future__ import annotations

from enum import StrEnum


class KeyCheck(StrEnum):
    """How a pasted or received key or secret looks."""

    OK = "ok"
    MISTYPED = "mistyped"
    """A character is wrong or missing: the checksum does not match, or an older value has a character no key has."""
    NOT_A_KEY = "not_a_key"
