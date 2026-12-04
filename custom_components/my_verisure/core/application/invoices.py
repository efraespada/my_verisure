"""Scope private invoice queries and transient invoice selections."""

from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
from secrets import token_hex
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .remote_revision import revision_date

INVOICES_UNAVAILABLE = "Verisure invoices are unavailable for this installation"
_MAX_INVOICES = 256
_MAX_ROSTERS = 8
_SELECTION_SECONDS = 300


@dataclass(frozen=True, repr=False)
class InvoiceScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> "InvoiceScope":
        if ("51" not in context.services or context.panel not in LEGACY_PANELS | PARTITION_PANELS
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(INVOICES_UNAVAILABLE)
        material = ("invoices", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(INVOICES_UNAVAILABLE)


@dataclass(frozen=True, repr=False)
class InvoiceTarget:
    number: str
    contract: str


@dataclass(frozen=True, repr=False)
class Invoice:
    target: InvoiceTarget
    issued: date | None


class InvoiceRow(TypedDict):
    date: str | None
    reference: str


class InvoiceList(TypedDict):
    invoices: list[InvoiceRow]
    omitted: int


class InvoiceRepository(Protocol):
    async def invoices(
        self, context: ManagementContext, scope: InvoiceScope, guard: Callable[[], None],
    ) -> tuple[list[Invoice], int]: ...

    async def invoice_document(
        self, context: ManagementContext, scope: InvoiceScope, target: InvoiceTarget, guard: Callable[[], None],
    ) -> bytes: ...


def _identifier(value: object) -> str | None:
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_./ -]{1,128}", value) and value.strip() == value:
        return value
    return None


def invoice_observation(payload: Mapping[str, object]) -> tuple[list[Invoice], int]:
    """Keep distinct invoice targets and admit only proven document identities."""
    rows = payload.get("invoices")
    if not isinstance(rows, list) or len(rows) > _MAX_INVOICES:
        raise ManagementError(INVOICES_UNAVAILABLE)
    invoices: dict[InvoiceTarget, Invoice] = {}
    omitted = 0
    for row in rows:
        if not isinstance(row, Mapping):
            omitted += 1
            continue
        number, contract = _identifier(row.get("numInvoice")), _identifier(row.get("contract"))
        if number is None or contract is None:
            omitted += 1
            continue
        target = InvoiceTarget(number, contract)
        invoice = Invoice(target, revision_date(row.get("date")))
        if invoices.setdefault(target, invoice) != invoice:
            raise ManagementError(INVOICES_UNAVAILABLE)
    return list(invoices.values()), omitted


@dataclass(repr=False)
class _InvoiceRoster:
    targets: dict[str, InvoiceTarget]
    expires: float


class InvoiceSelections:
    """Keep one volatile roster per HA refresh-token owner and provider scope."""

    def __init__(self) -> None:
        self._scope: InvoiceScope | None = None
        self._rosters: OrderedDict[str, _InvoiceRoster] = OrderedDict()

    def synchronize(self, scope: InvoiceScope | None) -> None:
        if scope != self._scope:
            self._rosters.clear()
            self._scope = scope

    def expire(self, now: float) -> float | None:
        while self._rosters:
            first = next(iter(self._rosters.values()))
            if first.expires > now:
                return first.expires
            self._rosters.popitem(last=False)
        return None

    def publish(
        self, scope: InvoiceScope, actor: str, invoices: list[Invoice], omitted: int, *, now: float,
    ) -> InvoiceList:
        self.synchronize(scope)
        self.expire(now)
        self._rosters.pop(actor, None)
        visible: list[InvoiceRow] = []
        targets = {}
        for invoice in invoices:
            reference = token_hex(16)
            targets[reference] = invoice.target
            visible.append({"date": invoice.issued.isoformat() if invoice.issued else None, "reference": reference})
        if targets:
            self._rosters[actor] = _InvoiceRoster(targets, now + _SELECTION_SECONDS)
            if len(self._rosters) > _MAX_ROSTERS:
                self._rosters.popitem(last=False)
        return {"invoices": visible, "omitted": omitted}

    def require(self, scope: InvoiceScope, actor: str, reference: str, *, now: float) -> InvoiceTarget:
        self.expire(now)
        roster = self._rosters.get(actor)
        target = roster.targets.get(reference) if roster is not None and scope == self._scope else None
        if target is None:
            raise ManagementError(INVOICES_UNAVAILABLE)
        return target
