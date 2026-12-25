from __future__ import annotations

import re

_USABLE = re.compile(r"[\x21-\x7e]+")


def clean_secret(value: str) -> str | None:
    """
    An API key or a webhook secret as it is used: spaces and line breaks around it are dropped, since a value read from a
    file often ends with one. None when nothing is left, or when a character is left that no key or secret has.
    """
    text = value.strip(" \t\r\n")
    return text if _USABLE.fullmatch(text) else None
