from __future__ import annotations

import re

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)


def check_uuid(value: object, what: str) -> None:
    """Ids are UUIDs; anything else (such as "..") could make the request reach another path with your key. ``what`` starts the message."""
    if not isinstance(value, str) or not _UUID.fullmatch(value):
        raise ValueError(f"{what}, like 7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
