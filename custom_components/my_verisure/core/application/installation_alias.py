"""Private remote installation alias and exact reviewed rename intent."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


INSTALLATION_ALIAS_UNAVAILABLE = "The Verisure installation alias is unavailable"
INSTALLATION_ALIAS_EXPIRED = "Read the Verisure installation alias again before changing it"


class InstallationAliasUnconfirmed(ManagementError):
    """The provider may have accepted the rename. Read before retrying."""


def installation_alias_input(value: object) -> str:
    """Match the official UTF-16 limit and reject blank or nonprintable input."""
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value.encode("utf-16-le")) > 30:
        raise ManagementError("Use a printable installation alias of up to 15 characters")
    return value


def installation_alias(payload: Mapping[str, object], installation: str) -> str | None:
    """Check the result identity and keep a printable legacy alias read-only until edited."""
    data = payload.get("fullData")
    if not isinstance(data, Mapping) or data.get("installationNumber") != installation or "alias" not in data:
        raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE)
    value = data["alias"]
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not value.isprintable() or len(value.encode("utf-16-le")) > 256:
        raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE)
    return value


@dataclass(frozen=True, repr=False)
class InstallationAliasScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> InstallationAliasScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "90" not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE)
        material = ("installation-alias-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE)


def installation_alias_baseline(alias: str | None) -> str:
    return sha256(json.dumps(alias).encode()).hexdigest()


class InstallationAliasVariables(TypedDict):
    alias: str


@dataclass(frozen=True, repr=False)
class InstallationAliasReview:
    reference: str
    scope: InstallationAliasScope
    actor: str
    baseline: str
    deadline: float

    def require(self, scope: InstallationAliasScope, actor: str, reference: str, now: float) -> None:
        if scope != self.scope or actor != self.actor or now >= self.deadline or not compare_digest(reference, self.reference):
            raise ManagementError(INSTALLATION_ALIAS_EXPIRED)

    def variables(self, current: str | None, desired: str) -> InstallationAliasVariables:
        """Build a one-field mutation only against the reviewed provider baseline."""
        if installation_alias_baseline(current) != self.baseline:
            raise ManagementError(INSTALLATION_ALIAS_EXPIRED)
        return {"alias": installation_alias_input(desired)}


class InstallationAliasRepository(Protocol):
    async def read_installation_alias(
        self, context: ManagementContext, scope: InstallationAliasScope, guard: Callable[[], None],
    ) -> str | None:
        ...

    async def change_installation_alias(
        self, context: ManagementContext, review: InstallationAliasReview, desired: str, guard: Callable[[], None],
    ) -> tuple[str | None, bool]:
        ...
