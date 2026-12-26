from __future__ import annotations

import json
from typing import NoReturn


def parse_json(text: bytes | str) -> object:
    """
    The value of a JSON text; a ValueError for text that is no JSON, or that is nested too deeply to read. Bytes are UTF-8
    without a byte order mark, and NaN and Infinity are no JSON; json.loads alone takes other encodings and both words.
    """
    try:
        value: object = json.loads(text.decode("utf-8") if isinstance(text, bytes) else text, parse_constant=_refuse_constant)
    except RecursionError as error:
        raise ValueError("The JSON is nested too deeply") from error
    return value


def _refuse_constant(name: str) -> NoReturn:
    raise ValueError(f"{name} is not JSON")
