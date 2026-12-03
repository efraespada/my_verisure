"""Confine a reviewed mailbox change to one message and provider session.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any, Protocol

from .management import ManagementAction, ManagementContext, ManagementError
from .private_history import InboxPage, inbox_message, inbox_rows
from .private_sms import PrivateRequest, RequestSmsVerification, private_time

_EXPIRED = "Open a new private inbox review"
_STALE = "The selected inbox message has changed or is unavailable"


@dataclass(frozen=True, repr=False)
class InboxSelection:
    """The client names a volatile receipt and message, independent of raw IDs."""

    instance: str
    category: str
    receipt: int
    reference: str

    @classmethod
    def parse(cls, values: object) -> InboxSelection:
        if (not isinstance(values, Mapping) or set(values) != {"instance", "category", "receipt", "reference"}
                or not isinstance(instance := values["instance"], str) or re.fullmatch(r"[a-f0-9]{32}", instance) is None
                or not isinstance(category := values["category"], str) or category not in ("ALARM", "EVENT")
                or type(receipt := values["receipt"]) is not int or not 1 <= receipt <= 2**53 - 1
                or not isinstance(reference := values["reference"], str) or re.fullmatch(r"[a-f0-9]{64}", reference) is None):
            raise ManagementError(_STALE)
        return cls(instance, category, receipt, reference)


@dataclass(frozen=True, repr=False)
class InboxReadReceipt:
    """Always follows acceptance. A missing page means acceptance only."""

    page: dict[str, Any] | None


class InboxReadDialogue(Protocol):
    """Entry-owned presentation uses the dialogue without importing its adapter."""

    @property
    def choices(self) -> dict[str, str]: ...

    def close(self) -> None: ...

    async def submit(self) -> InboxReadReceipt | None: ...

    async def send_sms(self, choice: object) -> None: ...

    async def verify(self, code: object) -> InboxReadReceipt: ...


class InboxReadStateRepository(Protocol):
    """Factory for one fixed, independently scoped read-state dialogue."""

    def inbox_read_state_client(
        self, context: ManagementContext, request: InboxReadRequest, guard: Callable[[], None],
    ) -> InboxReadDialogue: ...


def _session_binding(context: ManagementContext, session: object) -> str:
    if not context.supports(ManagementAction.LIST_INBOX, None) or not isinstance(session, str) or not session:
        raise ManagementError(_EXPIRED)
    return sha256(json.dumps([context.installation_id, context.panel, context.capabilities, session]).encode()).hexdigest()


def _revision(item: Mapping[str, Any]) -> str:
    return sha256(json.dumps([item.get(field) for field in ("title", "body", "occurred_at")]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class InboxReadScope:
    """Retain a session digest and one deadline for the entire change."""

    installation: str
    binding: str
    opened_at: float
    deadline: float

    @classmethod
    def open(cls, context: ManagementContext, session: object, *, now: float) -> InboxReadScope:
        current = private_time(now, _EXPIRED)
        return cls(context.installation_id, _session_binding(context, session), current, current + 300)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self.installation != context.installation_id or self.binding != _session_binding(context, session):
            raise ManagementError(_EXPIRED)

    def require_time(self, now: float) -> None:
        if not self.opened_at <= private_time(now, _EXPIRED) < self.deadline:
            raise ManagementError(_EXPIRED)


@dataclass(frozen=True, repr=False)
class InboxReadRequest(PrivateRequest):
    """Bind the origin and explicit inverse of a reviewed Boolean read state."""

    scope: InboxReadScope
    page: InboxPage
    reference: str
    revision: str
    expected_unread: bool

    @property
    def desired_unread(self) -> bool:
        return not self.expected_unread

    @classmethod
    def from_review(cls, scope: InboxReadScope, page: InboxPage, item: Mapping[str, Any]) -> InboxReadRequest:
        page = InboxPage.parse({"category": page.category, "page": page.page})
        reference = item.get("reference")
        unread = item.get("unread")
        occurred_at = item.get("occurred_at")
        if (not isinstance(reference, str) or re.fullmatch(r"[a-f0-9]{64}", reference) is None
                or type(unread) is not bool
                or not isinstance(occurred_at, str) or not occurred_at.strip()):
            raise ManagementError(_STALE)
        return cls(scope, page, reference, _revision(item), unread)


class InboxReadVerification(RequestSmsVerification):
    """A challenge belongs to the reviewed notification change only."""

    request_type = InboxReadRequest
    context_name = "inbox"


@dataclass(frozen=True, repr=False)
class InboxReadChange:
    """The provider identifier remains local to the exact mutation packet."""

    notification_id: str
    unread: bool

    def variables(self) -> dict[str, Any]:
        return {"operation": "UNREAD" if self.unread else "READ", "notifications": [self.notification_id]}


def inbox_change_target(payload: object, request: InboxReadRequest, *, unread: bool) -> InboxReadChange:
    """Resolve the same unique literal record within the reviewed category/page."""
    if not isinstance(payload, Mapping) or payload.get("res") != "OK":
        raise ManagementError(_STALE)
    _, rows = inbox_rows(payload, request.page)
    matches = [
        (row, item) for row in rows
        if (item := inbox_message(row, request.page.category, request.scope.installation))["reference"] == request.reference
    ]
    if len(matches) != 1:
        raise ManagementError(_STALE)
    row, item = matches[0]
    identifier = row.get("notificationId")
    if (not isinstance(identifier, str) or not identifier.strip() or identifier != identifier.strip()
            or item["unread"] is not unread or item["title"] != row.get("title") or item["body"] != row.get("body")
            or _revision(item) != request.revision):
        raise ManagementError(_STALE)
    return InboxReadChange(identifier, request.desired_unread)
