from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar

from stablevoy.model.fields import Fields
from stablevoy.model.webhook_delivery_attempt import WebhookDeliveryAttempt


@dataclass(frozen=True)
class WebhookEventRecord:
    """
    A webhook event as Stablevoy keeps it, with its delivery to the store's endpoint. The event your endpoint receives is
    WebhookEvent.
    """

    PENDING: ClassVar[str] = "pending"
    DELIVERED: ClassVar[str] = "delivered"
    FAILED: ClassVar[str] = "failed"

    id: str
    """The same id the webhook body carries."""
    type: str
    delivery_status: str
    """
    PENDING, DELIVERED or FAILED. PENDING with one or more attempts: the endpoint refused the event and it is sent again at
    next_attempt_at. FAILED: every retry was used up.
    """
    attempts: int
    next_attempt_at: datetime
    last_error: str | None
    """The error of the last failed attempt; None once the event is delivered."""
    created_at: datetime
    deliveries: tuple[WebhookDeliveryAttempt, ...]

    @classmethod
    def from_fields(cls, f: Fields) -> WebhookEventRecord:
        return cls(
            f.string("id"),
            f.string("type"),
            f.string("deliveryStatus"),
            f.integer("attempts"),
            f.date("nextAttemptAt"),
            f.nullable_string("lastError"),
            f.date("createdAt"),
            f.objects("deliveries", WebhookDeliveryAttempt.from_fields),
        )
