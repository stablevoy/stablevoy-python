from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest

from stablevoy import UnexpectedResponseError
from stablevoy.json_text import parse_json
from stablevoy.model.fields import Fields

from .support import VECTORS


@pytest.mark.parametrize(
    ("data", "read", "message"),
    [
        ({"a": 1}, lambda f: f.string("b"), "x.b is missing"),
        ({"a": 1}, lambda f: f.string("a"), "x.a is not a string"),
        ({"a": 1}, lambda f: f.nullable_string("a"), "x.a is not a string or null"),
        ({"a": "1"}, lambda f: f.integer("a"), "x.a is not a whole number, 0 or more"),
        ({"a": True}, lambda f: f.integer("a"), "x.a is not a whole number, 0 or more"),
        ({"a": 1.5}, lambda f: f.nullable_integer("a"), "x.a is not a whole number, 0 or more, or null"),
        ({"a": False}, lambda f: f.nullable_integer("a"), "x.a is not a whole number, 0 or more, or null"),
        ({"a": "-1"}, lambda f: f.amount("a"), "x.a is not an amount in digits"),
        ({"a": 1}, lambda f: f.boolean("a"), "x.a is not a boolean"),
        ({"a": "yesterday-ish"}, lambda f: f.date("a"), "x.a is not an ISO 8601 date with a time zone"),
        ({"a": "2026-10-25T10:00:00"}, lambda f: f.date("a"), "x.a is not an ISO 8601 date with a time zone"),
        ({"a": {"k": 1}}, lambda f: f.values("a"), "x.a is not a list"),
        ({"a": [1]}, lambda f: f.strings("a"), "x.a is not a list of strings"),
        ({"a": [1, 2]}, lambda f: f.child("a"), "x.a is not a JSON object"),
    ],
)
def test_names_the_field_that_is_missing_or_wrong(data: dict[str, object], read: Callable[[Fields], object], message: str) -> None:
    with pytest.raises(UnexpectedResponseError, match=message.replace(".", "\\.")):
        read(Fields(data, "x"))


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"a": {"k": 1}}, "x.a is not a list"),
        ({"a": [{"k": 1}, 2]}, "x.a[1] is not a JSON object"),
        ({"a": [{"k": "z"}]}, "x.a[0].k is not a whole number, 0 or more"),
    ],
)
def test_names_the_list_or_item_that_is_wrong(data: dict[str, object], message: str) -> None:
    with pytest.raises(UnexpectedResponseError, match=re.escape(message)):
        Fields(data, "x").objects("a", lambda i: i.integer("k"))


def test_parses_each_object_of_a_list_also_a_top_level_answer() -> None:
    assert Fields({"a": [{"k": 1}, {"k": 2}]}, "x").objects("a", lambda i: i.integer("k")) == (1, 2)
    assert Fields.list_of([], "top", lambda i: i.integer("k")) == ()
    with pytest.raises(UnexpectedResponseError, match="top is not a list"):
        Fields.list_of({"k": 1}, "top", lambda i: i.integer("k"))


def of_json(text: str) -> Fields:
    return Fields.of(parse_json(f'{{"a":{text}}}'), "x")


@pytest.mark.parametrize(("text", "expected"), VECTORS["numbers"]["accepted"].items())
def test_reads_numbers_by_the_rule_of_every_sdk(text: str, expected: int) -> None:
    for read in (of_json(text).integer("a"), of_json(text).nullable_integer("a")):
        assert read == expected
        assert type(read) is int


@pytest.mark.parametrize("text", VECTORS["numbers"]["refused"])
def test_refuses_numbers_by_the_rule_of_every_sdk(text: str) -> None:
    # NaN and Infinity are no JSON at all, so the parser refuses them first.
    with pytest.raises((UnexpectedResponseError, ValueError)):
        of_json(text).integer("a")


@pytest.mark.parametrize("text", VECTORS["amounts"]["accepted"])
def test_reads_amounts_by_the_rule_of_every_sdk(text: str) -> None:
    assert Fields({"a": text}, "x").amount("a") == text


@pytest.mark.parametrize("text", VECTORS["amounts"]["refused"])
def test_refuses_amounts_by_the_rule_of_every_sdk(text: str) -> None:
    with pytest.raises(UnexpectedResponseError, match="an amount in digits"):
        Fields({"a": text}, "x").amount("a")


@pytest.mark.parametrize(("text", "milliseconds"), VECTORS["dates"]["accepted"].items())
def test_reads_dates_by_the_rule_of_every_sdk(text: str, milliseconds: int) -> None:
    read = Fields({"a": text}, "x").date("a")
    assert (read - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1) == milliseconds


@pytest.mark.parametrize("text", VECTORS["dates"]["refused"])
def test_refuses_dates_by_the_rule_of_every_sdk(text: str) -> None:
    with pytest.raises(UnexpectedResponseError, match="an ISO 8601 date with a time zone"):
        Fields({"a": text}, "x").date("a")


def test_reads_nulls_and_dates() -> None:
    f = Fields({"s": None, "i": None, "d": None, "e": "2026-10-25T10:00:00.000Z"}, "x")
    assert (f.nullable_string("s"), f.nullable_integer("i"), f.nullable_date("d")) == (None, None, None)
    assert f.nullable_date("e") is not None


@pytest.mark.parametrize("value", [[1, 2], None, "text"])
def test_refuses_what_is_no_object(value: object) -> None:
    with pytest.raises(UnexpectedResponseError):
        Fields.of(value, "x")
