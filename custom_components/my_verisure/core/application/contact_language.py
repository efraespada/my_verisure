"""Installation communication language and its single-use interactive review."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from hmac import compare_digest
import json
import re
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


CONTACT_LANGUAGE_UNAVAILABLE = "The installation contact language is unavailable"
CONTACT_LANGUAGE_EXPIRED = "Read the installation contact language again before changing it"
_LANGUAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")


def contact_language_id(value: object) -> str:
    if not isinstance(value, str) or _LANGUAGE.fullmatch(value) is None:
        raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
    return value


class ContactLanguageUnconfirmed(ManagementError):
    """The provider may have accepted the write. A fresh read is required."""


@dataclass(frozen=True, repr=False)
class ContactLanguageScope:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> ContactLanguageScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or not context.capabilities
                or not isinstance(session, str) or not session):
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
        material = ("installation-contact-language-v1", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)


class LanguageOption(TypedDict):
    id: str
    label: str


class ContactProcessStatus(StrEnum):
    UNKNOWN = "UNKNOWN"
    SOFT_VALIDATED = "SOFT_VALIDATED"
    IN_PROGRESS = "IN_PROGRESS"
    FAILED = "FAILED"

    @classmethod
    def parse(cls, value: object) -> ContactProcessStatus | None:
        if not isinstance(value, str):
            return None
        try:
            return cls(value)
        except ValueError:
            return None


class ContactChannelStatus(TypedDict):
    email: ContactProcessStatus | None
    phone: ContactProcessStatus | None


@dataclass(frozen=True, repr=False)
class ContactLanguages:
    current: str | None
    options: tuple[tuple[str, str], ...]

    @classmethod
    def parse(cls, payload: Mapping[str, object]) -> ContactLanguages:
        data, rows = payload.get("data"), payload.get("languages")
        if not isinstance(data, Mapping) or "lang" not in data or not isinstance(rows, list) or len(rows) > 40:
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
        current = data["lang"]
        if current is not None and (not isinstance(current, str) or _LANGUAGE.fullmatch(current) is None):
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
        options: dict[str, str] = {}
        for row in rows:
            if not isinstance(row, Mapping):
                raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
            code, label = row.get("id"), row.get("desc")
            if (not isinstance(code, str) or _LANGUAGE.fullmatch(code) is None or code in options
                    or not isinstance(label, str) or not label.strip() or len(label) > 80 or not label.isprintable()):
                raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
            options[code] = label
        return cls(current if current in options else None, tuple(sorted(options.items())))

    def choices(self) -> list[LanguageOption]:
        return [{"id": code, "label": label} for code, label in self.options]

    def baseline(self) -> str:
        return sha256(json.dumps((self.current, self.options)).encode()).hexdigest()

    def require_choice(self, desired: object) -> str:
        if self.current is None or not isinstance(desired, str) or desired not in dict(self.options):
            raise ManagementError(CONTACT_LANGUAGE_EXPIRED)
        return desired


@dataclass(frozen=True, repr=False)
class ContactCommunications:
    language: ContactLanguages | None
    channels: ContactChannelStatus

    @classmethod
    def parse(cls, payload: Mapping[str, object]) -> ContactCommunications:
        data = payload.get("data")
        if not isinstance(data, Mapping):
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)
        try:
            language = ContactLanguages.parse(payload)
        except ManagementError:
            if "emailProcessStatus" not in data and "phoneProcessStatus" not in data:
                raise
            language = None
        return cls(language, {
            "email": ContactProcessStatus.parse(data.get("emailProcessStatus")),
            "phone": ContactProcessStatus.parse(data.get("phoneProcessStatus")),
        })

    def require_reviewed_language(self, baseline: str) -> ContactLanguages:
        if self.language is None or self.language.baseline() != baseline:
            raise ManagementError(CONTACT_LANGUAGE_EXPIRED)
        return self.language


@dataclass(frozen=True, repr=False)
class ContactLanguageReview:
    reference: str
    scope: ContactLanguageScope
    actor: str
    baseline: str
    deadline: float

    def require(self, scope: ContactLanguageScope, actor: str, reference: str, now: float) -> None:
        if scope != self.scope or actor != self.actor or now >= self.deadline or not compare_digest(reference, self.reference):
            raise ManagementError(CONTACT_LANGUAGE_EXPIRED)


class ContactLanguageRepository(Protocol):
    async def contact_languages(
        self, context: ManagementContext, scope: ContactLanguageScope, guard: Callable[[], None],
    ) -> ContactCommunications:
        ...

    async def change_contact_language(
        self, context: ManagementContext, review: ContactLanguageReview, desired: str, guard: Callable[[], None],
    ) -> tuple[ContactCommunications, bool]:
        ...
