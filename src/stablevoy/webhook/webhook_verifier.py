from __future__ import annotations

import hashlib
import hmac
import re

from stablevoy.errors.signature_error import SignatureError
from stablevoy.errors.unexpected_response_error import UnexpectedResponseError
from stablevoy.json_text import parse_json
from stablevoy.keys.clean_secret import clean_secret
from stablevoy.keys.keeps_secret import KeepsSecret
from stablevoy.model.fields import Fields
from stablevoy.time.clock import Clock
from stablevoy.time.system_clock import SystemClock
from stablevoy.webhook.webhook_event import WebhookEvent

# The two parts of the header that count, each whole: a part of another form is passed over, as a future version may add one.
_TIMESTAMP_PART = re.compile(r"[ \t]*t=([0-9]{1,12})[ \t]*")
_SIGNATURE_PART = re.compile(r"[ \t]*v1=([0-9a-f]{64})[ \t]*")


class WebhookVerifier(KeepsSecret):
    """
    Checks the X-Stablevoy-Signature header of a webhook (t=<unix>,v1=<hex hmac-sha256(secret, t + "." + raw body)>) and
    returns the event. Pass the raw request body exactly as received, before any JSON parsing.
    """

    def __init__(self, secret: str, tolerance_seconds: int, clock: Clock) -> None:
        """
        ``secret`` is the webhook signing secret of the store (svwhsec_...; older whsec_... secrets keep working),
        ``tolerance_seconds`` how old a signature may be, ``clock`` the time to compare it with. WebhookVerifier.create()
        passes the system clock.
        """
        text = clean_secret(secret)
        if text is None:
            raise ValueError(
                "The webhook signing secret is empty or has a space, a line break or another character a secret never has. "
                "It is shown once when you set the webhook URL in the dashboard."
            )
        if tolerance_seconds < 1:
            raise ValueError("tolerance_seconds must be at least 1")
        self._secret = text.encode()
        self._tolerance = tolerance_seconds
        self._clock = clock

    @classmethod
    def create(cls, secret: str, *, tolerance_seconds: int = 300) -> WebhookVerifier:
        """The verifier for a server: the system clock, signatures up to tolerance_seconds (300 by default) old."""
        return cls(secret, tolerance_seconds, SystemClock())

    def verify(self, raw_body: bytes | str, signature_header: str | None) -> WebhookEvent:
        try:
            body = raw_body.encode() if isinstance(raw_body, str) else raw_body
        except UnicodeEncodeError as error:
            raise SignatureError("The webhook body is not UTF-8 text; pass the raw bytes of the request") from error
        timestamp, signatures = self._parse(signature_header or "")
        if abs(self._clock.now() - timestamp) > self._tolerance:
            raise SignatureError("The webhook signature is too old or from the future; check the server clock")
        expected = hmac.new(self._secret, str(timestamp).encode() + b"." + body, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(expected, signature) for signature in signatures):
            raise SignatureError("The webhook signature does not match: wrong secret, or the body was changed")
        try:
            decoded = parse_json(body)
        except ValueError as error:
            raise SignatureError("The webhook is signed but its body is not JSON") from error
        try:
            return WebhookEvent.from_fields(Fields.of(decoded, "event"))
        except UnexpectedResponseError as error:
            raise SignatureError(f"The webhook is signed but its body is not a Stablevoy event: {error}") from error

    @staticmethod
    def _parse(header: str) -> tuple[int, list[str]]:
        if not header.strip():
            raise SignatureError("The X-Stablevoy-Signature header is missing")
        timestamp: int | None = None
        signatures: list[str] = []
        for part in header.split(","):
            if time := _TIMESTAMP_PART.fullmatch(part):
                timestamp = int(time[1])
            elif signature := _SIGNATURE_PART.fullmatch(part):
                signatures.append(signature[1])
        if timestamp is None or not signatures:
            raise SignatureError("The X-Stablevoy-Signature header is malformed")
        return timestamp, signatures
