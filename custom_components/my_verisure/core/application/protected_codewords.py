"""Private installation-codeword intents and single-request SMS authority.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re
from typing import Any
from uuid import uuid4

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .private_sms import PrivateRequest, RequestSmsVerification

_KINDS = ("securitas", "customer", "coercion")
_UNAVAILABLE = "Codeword reply is unavailable"
_EXPIRED = "Open a new private codeword form"


def _clock(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= 10**15 or not math.isfinite(value):
        raise ManagementError(_EXPIRED)
    return float(value)


def codewords_available(context: object) -> bool:
    """Use only positive typed owner-context grants for this ES private surface."""
    return bool(
        isinstance(context, ManagementContext)
        and isinstance(context.installation_id, str) and context.installation_id.strip()
        and len(context.installation_id) <= 128 and context.installation_id.isprintable()
        and isinstance(context.panel, str) and context.panel in LEGACY_PANELS | PARTITION_PANELS
        and isinstance(context.capabilities, str) and context.capabilities.strip() and len(context.capabilities) <= 16384
        and isinstance(context.services, Mapping) and "404" in context.services
    )


def _binding(context: object, session: object, generation: object) -> str:
    if (
        not codewords_available(context)
        or not isinstance(session, str) or not session.strip() or len(session) > 16384
        or type(generation) is not int or not 0 <= generation <= 10**9
    ):
        raise ManagementError(_EXPIRED)
    assert isinstance(context, ManagementContext)
    return sha256(json.dumps([context.installation_id, context.panel, context.capabilities, session, generation]).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class CodewordsScope:
    """Store a private binding, never the raw authenticated session."""

    binding: str
    instance: str
    opened_at: float
    deadline: float
    revision: int = 0

    @classmethod
    def open(cls, context: object, session: object, *, now: float, generation: object) -> CodewordsScope:
        current = _clock(now)
        binding = _binding(context, session, generation)
        assert isinstance(generation, int)
        return cls(binding, uuid4().hex, current, current + 300, generation)

    def require(self, context: object, session: object, *, now: float, generation: object) -> None:
        if (not self.opened_at <= _clock(now) < self.deadline or self.revision != generation
                or self.binding != _binding(context, session, generation)):
            raise ManagementError(_EXPIRED)

    def require_context(self, context: object, session: object) -> None:
        """Independently match actual transport headers to the original scope."""
        if self.binding != _binding(context, session, self.revision):
            raise ManagementError(_EXPIRED)


class CodewordsAuthority:
    """One entry revision; a dispatched edit retains only its own form lease."""

    def __init__(self) -> None:
        self.generation = 0
        self._claim: tuple[str, str, int] | None = None
        self._active: dict[str, tuple[str, float]] = {}

    def _purge(self, now: float) -> None:
        for instance, (_, deadline) in tuple(self._active.items()):
            if now >= deadline:
                del self._active[instance]
                if self._claim is not None and self._claim[0] == instance:
                    self._claim = None

    def open(self, context: object, session: object, *, now: float) -> CodewordsScope:
        self._purge(_clock(now))
        if len(self._active) >= 64:
            raise ManagementError("Close an existing private codeword form")
        scope = CodewordsScope.open(context, session, now=now, generation=self.generation)
        self._active[scope.instance] = (scope.binding, scope.deadline)
        return scope

    def _owns(self, scope: CodewordsScope) -> bool:
        return self._claim is not None and self._claim[:2] == (scope.instance, scope.binding)

    def require(self, scope: object, context: object, session: object, *, now: float) -> None:
        if not isinstance(scope, CodewordsScope):
            raise ManagementError(_EXPIRED)
        self._purge(_clock(now))
        if self._active.get(scope.instance) != (scope.binding, scope.deadline):
            raise ManagementError(_EXPIRED)
        generation = self._claim[2] if self._owns(scope) and self._claim is not None else self.generation
        scope.require(context, session, now=now, generation=generation)

    def claim(self, scope: CodewordsScope, context: object, session: object, *, now: float) -> None:
        self.require(scope, context, session, now=now)
        if self._owns(scope):
            return
        if self.generation >= 10**9:
            raise ManagementError(_EXPIRED)
        self._claim = (scope.instance, scope.binding, self.generation)
        self.generation += 1

    def release(self, scope: CodewordsScope) -> None:
        if self._active.get(scope.instance) == (scope.binding, scope.deadline):
            del self._active[scope.instance]
        if self._owns(scope):
            self._claim = None


@dataclass(frozen=True, repr=False)
class CodewordsSnapshot:
    """Bounded literal words exist only in the owning private dialogue."""

    _words: tuple[tuple[str, str | None], ...]
    weak: tuple[str, ...] | None

    @classmethod
    def parse(cls, value: object) -> CodewordsSnapshot:
        if not isinstance(value, Mapping) or set(value) != {*_KINDS, "wordsKO"}:
            raise ManagementError(_UNAVAILABLE)
        words = []
        for key in _KINDS:
            word = value[key]
            if word is not None and (not isinstance(word, str) or len(word) > 128 or word and not word.isprintable()):
                raise ManagementError(_UNAVAILABLE)
            words.append((key, word))
        weak = value["wordsKO"]
        if weak is not None:
            if not isinstance(weak, str) or len(weak) > 64:
                raise ManagementError(_UNAVAILABLE)
            codes = weak.split(",") if weak else []
            if any(code not in _KINDS for code in codes) or len(set(codes)) != len(codes):
                raise ManagementError(_UNAVAILABLE)
            weak = tuple(sorted(codes))
        return cls(tuple(words), weak)

    def values(self) -> dict[str, str | None]:
        return dict(self._words)


@dataclass(frozen=True, repr=False)
class CodewordEdit:
    """One normalized word and the complete privately observed original."""

    original: CodewordsSnapshot
    kind: str
    desired: str

    @classmethod
    def prepare(cls, original: object, kind: object, desired: object) -> CodewordEdit:
        if not isinstance(original, CodewordsSnapshot) or not isinstance(kind, str) or kind not in _KINDS or not isinstance(desired, str) or re.fullmatch(r"[a-zA-Z]{2,20}", desired) is None:
            raise ManagementError("Choose a supported word and 2–20 ASCII letters")
        normalized = desired.upper()
        if any(value is not None and value.upper() == normalized for key, value in original._words if key != kind):
            raise ManagementError("Choose a word different from the other codewords")
        return cls(original, kind, normalized)

    @property
    def noop(self) -> bool:
        current = self.original.values()[self.kind]
        return current is not None and current.upper() == self.desired

    def mutation_input(self, current: object) -> dict[str, str]:
        if not isinstance(current, CodewordsSnapshot) or current._words != self.original._words:
            raise ManagementError("Codewords changed; read them again before editing")
        return {} if self.noop else {self.kind: self.desired}

    def confirmed(self, current: object) -> bool:
        expected = self.original.values()
        if not self.noop:
            expected[self.kind] = self.desired
        return isinstance(current, CodewordsSnapshot) and current.values() == expected


@dataclass(frozen=True, repr=False)
class CodewordRequest(PrivateRequest):
    """Each read, preflight, write and readback has its own challenge identity."""

    scope: CodewordsScope
    phase: str
    edit: CodewordEdit | None = None
    current: CodewordsSnapshot | None = None

    def __post_init__(self) -> None:
        if (not isinstance(self.scope, CodewordsScope) or not isinstance(self.phase, str)
            or self.phase not in ("read", "preflight", "write", "readback")
            or (self.edit is not None if self.phase == "read" else not isinstance(self.edit, CodewordEdit))
            or (self.current is not None if self.phase != "write" else not isinstance(self.current, CodewordsSnapshot))):
            raise ManagementError(_EXPIRED)
        if self.phase == "write":
            assert isinstance(self.edit, CodewordEdit)
            if not self.edit.mutation_input(self.current):
                raise ManagementError("An unchanged codeword needs no write")

    @property
    def root(self) -> str:
        return "xSUpdateCodeWords" if self.phase == "write" else "xSCodeWords"

    @property
    def variables(self) -> dict[str, Any]:
        if self.phase == "write":
            assert self.edit is not None
            return {"input": self.edit.mutation_input(self.current)}
        return {}


class CodewordVerification(RequestSmsVerification):
    """Admit only the original typed codeword request to ordinary SMS."""

    request_type = CodewordRequest
    context_name = "codeword"


@dataclass(frozen=True, repr=False)
class CodewordWriteAccepted:
    """A provider accepted the write; authoritative readback is still required."""


class CodewordVerificationRequired(ManagementError):
    """Private authorization for exactly one read or mutation request."""

    def __init__(self, verification: CodewordVerification) -> None:
        super().__init__("Verisure requires SMS for this private codeword request")
        self.verification = verification
