"""Private key timeline scope, bounded pagination and attribution.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re
from typing import Any

from .management import LEGACY_PANELS, ManagementAction, ManagementContext, ManagementError
from .private_history import ActivityPage, activity_page

_LIMIT = 30
_MAX_OFFSET = 9990
_KEY_SIGNALS = (1, 2, 7, 8, 41, 42, 202, 203, 204, 205)
_UNAVAILABLE = "The private key activity page is unavailable"
_OPAQUE = re.compile(r"[a-f0-9]{64}")


def key_activity_available(context: ManagementContext) -> bool:
    """The official key link is a legacy-panel timeline backed by both services."""
    return (context.panel in LEGACY_PANELS and context.supports(ManagementAction.LIST_KEYRING, None)
            and context.supports(ManagementAction.LIST_ACTIVITY, None))


@dataclass(frozen=True, repr=False)
class KeyActivityTarget:
    reference: str
    slot: str
    alias: str

    def _cursor(self, binding: str, offset: int) -> str:
        data = json.dumps(["key-activity-v1", binding, self.reference, self.slot, self.alias, offset])
        return sha256(data.encode()).hexdigest()

    def require_cursor(self, binding: str, offset: int, cursor: str | None) -> None:
        if cursor is not None and not compare_digest(self._cursor(binding, offset), cursor):
            raise ManagementError(_UNAVAILABLE)

    def next_cursor(self, binding: str, offset: int) -> dict[str, int | str] | None:
        following = offset + _LIMIT
        return {"offset": following, "cursor": self._cursor(binding, following)} if following <= _MAX_OFFSET else None


@dataclass(frozen=True, repr=False)
class KeyActivityPage:
    offset: int
    cursor: str | None

    @classmethod
    def parse(cls, values: Mapping[str, object]) -> "KeyActivityPage":
        if not values:
            return cls(0, None)
        offset, cursor = values.get("offset"), values.get("cursor")
        if (set(values) != {"offset", "cursor"} or type(offset) is not int or not _LIMIT <= offset <= _MAX_OFFSET
                or offset % _LIMIT or not isinstance(cursor, str) or _OPAQUE.fullmatch(cursor) is None):
            raise ManagementError(_UNAVAILABLE)
        return cls(offset, cursor)

    def variables(self, target: KeyActivityTarget) -> dict[str, Any]:
        page = ActivityPage(self.offset, _LIMIT, None, None, _KEY_SIGNALS)
        return {**page.variables(), "alias": target.alias, "lix": target.slot}

    def project(self, target: KeyActivityTarget, payload: object, *, installation: str, binding: str) -> dict[str, Any]:
        if not isinstance(payload, Mapping) or not isinstance(rows := payload.get("reg"), list) or len(rows) > _LIMIT:
            raise ManagementError(_UNAVAILABLE)
        accepted = []
        for row in rows:
            if not isinstance(row, Mapping):
                raise ManagementError(_UNAVAILABLE)
            code = row.get("type")
            if isinstance(code, str) and re.fullmatch(r"[0-9]{1,6}", code):
                code = int(code)
            if type(code) is int and code in _KEY_SIGNALS and row.get("keyname") == target.alias:
                accepted.append({"type": code, **{key: row.get(key) for key in ("idSignal", "time", "alias", "signalType")}})
        page = ActivityPage(self.offset, _LIMIT, None, None, _KEY_SIGNALS)
        observation = activity_page({"reg": accepted}, page, installation)
        return {
            "alias": target.alias, "offset": self.offset,
            "items": [{key: item[key] for key in ("reference", "title", "kind", "signal_type", "occurred_at")}
                      for item in observation["items"]],
            "unattributed": len(rows) - len(accepted),
            "next": target.next_cursor(binding, self.offset) if len(rows) == _LIMIT else None,
        }
