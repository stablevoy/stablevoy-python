from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from typing import TypeVar

from stablevoy.errors.unexpected_response_error import UnexpectedResponseError
from stablevoy.time.utc_day import is_utc_day

T = TypeVar("T")

# 2^53 - 1: a larger number cannot be read exactly in every language the API has a library for, and the API sends none.
_MAX_COUNT = 9_007_199_254_740_991
_AMOUNT = re.compile(r"[0-9]+")
# An ISO 8601 moment with seconds and a zone, the only form the API sends. datetime.fromisoformat reads more forms.
_MOMENT = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,9})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


class Fields:
    """Strict reads from a decoded JSON object. A missing field or one of the wrong type is an error naming it, never a silent default."""

    def __init__(self, data: dict[str, object], path: str) -> None:
        self._data = data
        self._path = path

    @classmethod
    def of(cls, value: object, path: str) -> Fields:
        if not isinstance(value, dict):
            raise UnexpectedResponseError(f"{path} is not a JSON object")
        return cls(value, path)

    def string(self, key: str) -> str:
        value = self._value(key)
        if not isinstance(value, str):
            raise self._wrong(key, "a string")
        return value

    def nullable_string(self, key: str) -> str | None:
        value = self._value(key)
        if value is not None and not isinstance(value, str):
            raise self._wrong(key, "a string or null")
        return value

    def integer(self, key: str) -> int:
        """A whole number, 0 or more."""
        count = _count(self._value(key))
        if count is None:
            raise self._wrong(key, "a whole number, 0 or more")
        return count

    def nullable_integer(self, key: str) -> int | None:
        value = self._value(key)
        count = _count(value)
        if value is not None and count is None:
            raise self._wrong(key, "a whole number, 0 or more, or null")
        return count

    def amount(self, key: str) -> str:
        """An amount in the smallest unit of a token, sent as text because it can be larger than a number holds."""
        value = self.string(key)
        if _AMOUNT.fullmatch(value) is None:
            raise self._wrong(key, "an amount in digits")
        return value

    def boolean(self, key: str) -> bool:
        value = self._value(key)
        if not isinstance(value, bool):
            raise self._wrong(key, "a boolean")
        return value

    def date(self, key: str) -> datetime:
        return self._parse_date(key, self.string(key))

    def nullable_date(self, key: str) -> datetime | None:
        value = self.nullable_string(key)
        return None if value is None else self._parse_date(key, value)

    def strings(self, key: str) -> tuple[str, ...]:
        items = self.values(key)
        if not all(isinstance(item, str) for item in items):
            raise self._wrong(key, "a list of strings")
        return tuple(str(item) for item in items)

    def values(self, key: str) -> list[object]:
        value = self._value(key)
        if not isinstance(value, list):
            raise self._wrong(key, "a list")
        return value

    @staticmethod
    def list_of(value: object, path: str, parse: Callable[[Fields], T]) -> tuple[T, ...]:
        """Each item of a decoded JSON list of objects, parsed with ``parse``; the items are named path[0], path[1], ... in errors."""
        if not isinstance(value, list):
            raise UnexpectedResponseError(f"{path} is not a list")
        return tuple(parse(Fields.of(item, f"{path}[{i}]")) for i, item in enumerate(value))

    def objects(self, key: str, parse: Callable[[Fields], T]) -> tuple[T, ...]:
        """Each item of a list of objects, parsed with ``parse``."""
        return Fields.list_of(self.values(key), self.path_of(key), parse)

    def child(self, key: str) -> Fields:
        return Fields.of(self._value(key), self.path_of(key))

    def nullable_child(self, key: str) -> Fields | None:
        """An object or None; the key itself must be there."""
        return None if self._value(key) is None else self.child(key)

    def path_of(self, key: str) -> str:
        """Where a field of this object is, for error messages."""
        return f"{self._path}.{key}"

    def raw(self) -> dict[str, object]:
        """The object as decoded, for data this library does not model."""
        return self._data

    def _value(self, key: str) -> object:
        if key not in self._data:
            raise UnexpectedResponseError(f"{self.path_of(key)} is missing")
        return self._data[key]

    def _parse_date(self, key: str, value: str) -> datetime:
        match = _MOMENT.fullmatch(value)
        if match is None or not is_utc_day(match[1]):
            raise self._wrong(key, "an ISO 8601 date with a time zone")
        return datetime.fromisoformat(value)

    def _wrong(self, key: str, expected: str) -> UnexpectedResponseError:
        return UnexpectedResponseError(f"{self.path_of(key)} is not {expected}")


def _count(value: object) -> int | None:
    """Counts and amounts only. JSON does not tell 1999 from 1999.0, so a whole number written either way is the same one."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool):
        return None
    return value if 0 <= value <= _MAX_COUNT else None
