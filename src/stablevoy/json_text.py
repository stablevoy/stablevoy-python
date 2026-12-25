from __future__ import annotations

import json


def parse_json(text: bytes | str) -> object:
    """The value of a JSON text; a ValueError for text that is no JSON, or that is nested too deeply to read."""
    try:
        value: object = json.loads(text)
    except RecursionError as error:
        raise ValueError("The JSON is nested too deeply") from error
    return value
