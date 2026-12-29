from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class WebhookDeliveryAttempt:
    """One attempt to deliver a webhook event to the store's endpoint."""

    attempt: int
    """1 for the first attempt."""
    status_code: int | None
    """The HTTP status the endpoint answered; None when it could not be reached."""
    error: str | None
    """Why the attempt failed, such as "Endpoint answered HTTP 403"; None when it was delivered."""
    duration_ms: int
    attempted_at: datetime

    @classmethod
    def from_fields(cls, f: Fields) -> WebhookDeliveryAttempt:
        return cls(
            f.integer("attempt"),
            f.nullable_integer("statusCode"),
            f.nullable_string("error"),
            f.integer("durationMs"),
            f.date("attemptedAt"),
        )
