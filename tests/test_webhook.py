from __future__ import annotations

import base64
import copy
import hashlib
import hmac
import json
import pickle
import time
from dataclasses import dataclass

import pytest

from stablevoy import SignatureError, WebhookVerifier

from .support import VECTORS, example

SECRET: str = VECTORS["secret"]
PAID, TEST, PAID_WITH_SOURCE, PAYOUT_ATTENTION = VECTORS["cases"]


@dataclass
class At:
    now_seconds: int

    def now(self) -> int:
        return self.now_seconds


def test_accepts_what_the_api_signed_as_text_or_bytes() -> None:
    for case in VECTORS["cases"]:
        verifier = WebhookVerifier(SECRET, 300, At(case["timestamp"] + 10))
        body = json.loads(case["body"])
        assert verifier.verify(case["body"], case["header"]).id == body["id"]
        assert verifier.verify(case["body"].encode(), case["header"]).type == body["type"]


def test_reads_the_source_of_an_invoice_event_and_accepts_an_older_event_without_it() -> None:
    current = WebhookVerifier(SECRET, 300, At(PAID_WITH_SOURCE["timestamp"])).verify(PAID_WITH_SOURCE["body"], PAID_WITH_SOURCE["header"])
    assert current.invoice is not None
    assert current.invoice.source is not None
    assert (current.invoice.source.kind, current.invoice.source.platform, current.invoice.source.api_key_id) == (
        "plugin",
        "woocommerce",
        "2f6a8c1e-4b3d-4e5f-9a7b-8c9d0e1f2a3b",
    )
    older = WebhookVerifier(SECRET, 300, At(PAID["timestamp"])).verify(PAID["body"], PAID["header"])
    assert older.invoice is not None
    assert older.invoice.source is None


def test_accepts_a_stored_invoice_event_recorded_before_the_late_invoice_fields_without_them() -> None:
    older = WebhookVerifier(SECRET, 300, At(PAID["timestamp"])).verify(PAID["body"], PAID["header"])
    assert older.invoice is not None
    invoice = older.invoice
    assert (invoice.source, invoice.pricing, invoice.refunded_amount, invoice.fully_refunded, invoice.shortfall_usd_cents) == (
        None,
        None,
        None,
        None,
        None,
    )


def test_reads_every_late_invoice_field_an_event_carries() -> None:
    invoice = {**example("GET", "/v1/invoices/{invoiceId}", 200), "shortfallUsdCents": 80, "fullyRefunded": True}
    body = json.dumps(
        {
            "id": "e2a5c1d4-3b6f-4e8a-9c7d-1f2e3a4b5c6d",
            "type": "invoice.paid",
            "createdAt": "2026-12-18T10:00:00.000Z",
            "data": {"invoice": invoice},
        }
    )
    signature = hmac.new(SECRET.encode(), f"1000.{body}".encode(), hashlib.sha256).hexdigest()
    read = WebhookVerifier(SECRET, 300, At(1000)).verify(body, f"t=1000,v1={signature}").invoice
    assert read is not None
    assert read.source is not None
    assert (read.source.kind, read.pricing, read.refunded_amount, read.fully_refunded, read.shortfall_usd_cents) == (
        "plugin",
        None,
        (),
        True,
        80,
    )


def test_gives_the_data_of_a_payout_attention_event_without_an_invoice() -> None:
    assert PAYOUT_ATTENTION["name"] == "store.payout_attention"
    event = WebhookVerifier(SECRET, 300, At(PAYOUT_ATTENTION["timestamp"])).verify(PAYOUT_ATTENTION["body"], PAYOUT_ATTENTION["header"])
    assert event.type == "store.payout_attention"
    assert event.invoice is None
    payout = event.data["payout"]
    assert isinstance(payout, dict)
    assert (payout["status"], payout["blockedNetworks"], payout["dashboardUrl"]) == (
        "unacknowledged",
        ["base", "arbitrum"],
        "https://stablevoy.com/app/",
    )


def test_gives_the_invoice_of_an_invoice_event_and_the_data_of_others() -> None:
    event = WebhookVerifier(SECRET, 300, At(PAID["timestamp"])).verify(PAID["body"], PAID["header"])
    assert event.invoice is not None
    assert event.created_at.isoformat() == "2026-10-25T10:00:00+00:00"
    other = WebhookVerifier(SECRET, 300, At(TEST["timestamp"])).verify(TEST["body"], TEST["header"])
    assert other.invoice is None
    assert other.data["message"] == "Test event from Stablevoy, café"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"body": PAID["body"].replace("paid", "pa1d")}, "does not match"),
        ({"secret": "whsec_other"}, "does not match"),
        ({"header": None}, "header is missing"),
        ({"header": "  "}, "header is missing"),
        ({"header": "v1=abc"}, "malformed"),
        ({"header": f"t={PAID['timestamp']}"}, "malformed"),
        ({"header": f"t=99999999999999999999,v1={'a' * 64}"}, "malformed"),
        ({"header": f"t={PAID['timestamp']},v1=NOT-HEX"}, "malformed"),
        ({"now": PAID["timestamp"] + 301}, "too old"),
        ({"now": PAID["timestamp"] - 301}, "too old"),
    ],
)
def test_refuses_what_stablevoy_did_not_sign(change: dict[str, object], reason: str) -> None:
    case = {"body": PAID["body"], "header": PAID["header"], "secret": SECRET, "now": PAID["timestamp"], **change}
    with pytest.raises(SignatureError, match=reason):
        WebhookVerifier(str(case["secret"]), 300, At(int(str(case["now"])))).verify(str(case["body"]), case["header"])


@pytest.mark.parametrize("header", VECTORS["headers"]["accepted"])
def test_reads_the_header_by_the_rule_of_every_sdk(header: str) -> None:
    assert WebhookVerifier(SECRET, 300, At(PAID["timestamp"])).verify(PAID["body"], header).type == "invoice.paid"


@pytest.mark.parametrize("header", VECTORS["headers"]["refused"])
def test_refuses_a_header_by_the_rule_of_every_sdk(header: str) -> None:
    with pytest.raises(SignatureError):
        WebhookVerifier(SECRET, 300, At(PAID["timestamp"])).verify(PAID["body"], header)


@pytest.mark.parametrize("encoded", VECTORS["bodies"]["refusedBase64"].values(), ids=VECTORS["bodies"]["refusedBase64"])
def test_refuses_a_signed_body_that_is_not_strict_json(encoded: str) -> None:
    body = base64.b64decode(encoded)
    signature = hmac.new(SECRET.encode(), b"1000." + body, hashlib.sha256).hexdigest()
    with pytest.raises(SignatureError):
        WebhookVerifier(SECRET, 300, At(1000)).verify(body, f"t=1000,v1={signature}")


def test_refuses_a_text_body_that_cannot_be_encoded() -> None:
    with pytest.raises(SignatureError, match="pass the raw bytes"):
        WebhookVerifier(SECRET, 300, At(1000)).verify("\udc80", f"t=1000,v1={'a' * 64}")


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_cannot_be_pickled_and_a_copy_is_the_verifier_itself(protocol: int) -> None:
    verifier = WebhookVerifier.create(SECRET)
    with pytest.raises(TypeError, match="WebhookVerifier holds a secret and cannot be pickled"):
        pickle.dumps(verifier, protocol)
    assert copy.copy(verifier) is verifier
    assert copy.deepcopy(verifier) is verifier


def test_accepts_any_of_several_signatures() -> None:
    header = PAID["header"].replace(",v1=", f",v1={'0' * 64},v1=")
    assert WebhookVerifier(SECRET, 300, At(PAID["timestamp"])).verify(PAID["body"], header).type == "invoice.paid"


@pytest.mark.parametrize(("body", "reason"), [("hello", "is not JSON"), ('{"hello":"world"}', "is not a Stablevoy event")])
def test_refuses_a_signed_body_that_is_no_event(body: str, reason: str) -> None:
    signature = hmac.new(SECRET.encode(), f"1000.{body}".encode(), hashlib.sha256).hexdigest()
    with pytest.raises(SignatureError, match=reason):
        WebhookVerifier(SECRET, 300, At(1000)).verify(body, f"t=1000,v1={signature}")


def test_refuses_a_signed_body_nested_too_deeply_to_read() -> None:
    body = "[" * 200_000
    signature = hmac.new(SECRET.encode(), f"1000.{body}".encode(), hashlib.sha256).hexdigest()
    with pytest.raises(SignatureError, match="is not JSON"):
        WebhookVerifier(SECRET, 300, At(1000)).verify(body, f"t=1000,v1={signature}")


@pytest.mark.parametrize("secret", [" ", "\n", "\r\n", "whsec_first\nsecond", "whsec_\u00e9"])
def test_refuses_an_unusable_secret_without_repeating_it(secret: str) -> None:
    with pytest.raises(ValueError, match="The webhook signing secret is empty or has a space") as caught:
        WebhookVerifier.create(secret)
    assert "first" not in str(caught.value)


def test_accepts_a_secret_read_from_a_file_with_a_line_break_at_the_end() -> None:
    assert WebhookVerifier(f"{SECRET}\n", 300, At(PAID["timestamp"])).verify(PAID["body"], PAID["header"]).type == "invoice.paid"


def test_create_uses_the_system_clock_so_an_old_vector_is_refused() -> None:
    with pytest.raises(SignatureError, match="too old"):
        WebhookVerifier.create(SECRET).verify(PAID["body"], PAID["header"])


def test_create_takes_300_seconds_by_default_and_the_tolerance_it_is_given() -> None:
    def signed(at: int) -> str:
        return f"t={at},v1=" + hmac.new(SECRET.encode(), f"{at}.{PAID['body']}".encode(), hashlib.sha256).hexdigest()

    ten_minutes_ago = signed(int(time.time()) - 600)
    assert WebhookVerifier.create(SECRET, tolerance_seconds=900).verify(PAID["body"], ten_minutes_ago).type == "invoice.paid"
    assert WebhookVerifier.create(SECRET).verify(PAID["body"], signed(int(time.time()) - 60)).type == "invoice.paid"
    with pytest.raises(SignatureError, match="too old"):
        WebhookVerifier.create(SECRET).verify(PAID["body"], ten_minutes_ago)


@pytest.mark.parametrize(("secret", "tolerance"), [("", 300), ("whsec_x", 0)])
def test_needs_a_secret_and_a_positive_tolerance(secret: str, tolerance: int) -> None:
    with pytest.raises(ValueError, match=r"secret|tolerance"):
        WebhookVerifier(secret, tolerance, At(0))
    with pytest.raises(ValueError, match=r"secret|tolerance"):
        WebhookVerifier.create(secret, tolerance_seconds=tolerance)
