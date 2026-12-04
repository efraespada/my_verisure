"""Build a private CSV from the selected Verisure Activity search."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import csv
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
from typing import TYPE_CHECKING, Protocol

from .management import ManagementAction, ManagementContext, ManagementError

if TYPE_CHECKING:
    from .private_history import ActivityPage

ACTIVITY_EXPORT_UNAVAILABLE = "The Verisure Activity export is unavailable"
ACTIVITY_EXPORT_LIMIT = 300
_COLUMNS = ("time", "alias", "device", "myVerisureUser", "source")
_HEADERS = {
    "en": ("Date", "Alias", "Device", "User", "Source"),
    "es": ("Fecha", "Alias", "Dispositivo", "Usuario", "Origen"),
}
_FORMULA_PREFIXES = ("=", "+", "-", "@", "＝", "＋", "－", "＠")


@dataclass(frozen=True, repr=False)
class ActivityExportScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ActivityExportScope:
        if (not context.supports(ManagementAction.LIST_ACTIVITY, None) or not context.capabilities
                or not isinstance(session, str) or not session):
            raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)
        material = ("activity-export-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)


class ActivityExportRepository(Protocol):
    async def activity_export(
        self, context: ManagementContext, scope: ActivityExportScope, page: ActivityPage,
        language: str, guard: Callable[[], None],
    ) -> bytes:
        ...


def _literal_csv_cell(value: object, limit: int) -> str:
    if not isinstance(value, str) or len(value) > limit:
        return ""
    visible = value.replace("\t", " ").replace("\r", " ").replace("\n", " ")
    if visible and not visible.isprintable():
        return ""
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def activity_csv(payload: Mapping[str, object], language: str) -> bytes:
    """Keep verbatim fields in a BOM-prefixed, formula-safe semicolon CSV."""
    records = payload.get("reg")
    if not isinstance(records, list) or len(records) > ACTIVITY_EXPORT_LIMIT:
        raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)
    buffer = StringIO(newline="")
    document = csv.writer(buffer, delimiter=";", quoting=csv.QUOTE_ALL)
    document.writerow(_HEADERS["es" if language.startswith("es") else "en"])
    for row in records:
        if not isinstance(row, Mapping):
            raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)
        document.writerow(_literal_csv_cell(row.get(field), 128) for field in _COLUMNS)
    return buffer.getvalue().encode("utf-8-sig")
