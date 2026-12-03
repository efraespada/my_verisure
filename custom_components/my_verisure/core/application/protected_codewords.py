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

    @classmethod
    def open(cls, context: object, session: object, *, now: float, generation: object) -> CodewordsScope:
        current = _clock(now)
        return cls(_binding(context, session, generation), uuid4().hex, current, current + 300)

    def require(self, context: object, session: object, *, now: float, generation: object) -> None:
        if not self.opened_at <= _clock(now) < self.deadline or self.binding != _binding(context, session, generation):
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
class CodewordRequest:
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


class CodewordVerification:
    """Admit one send and one replay of exactly the blocked private request."""

    _request: CodewordRequest | None
    _hash: str
    _kind: str
    _choices: tuple[tuple[int, str], ...]
    _last_clock: float
    _stage: str

    @classmethod
    def open(cls, request: object, metadata: object, *, now: float) -> CodewordVerification:
        current = _clock(now)
        if (not isinstance(request, CodewordRequest) or not request.scope.opened_at <= current < request.scope.deadline
            or not isinstance(metadata, Mapping) or not isinstance(kind := metadata.get("auth-type"), str)
            or kind.upper() != "OTP" or metadata.get("auth-code") != "10001"
            or not isinstance(otp_hash := metadata.get("auth-otp-hash"), str) or not otp_hash.strip() or len(otp_hash) > 1024 or not otp_hash.isprintable()
            or not isinstance(phones := metadata.get("auth-phones"), list) or not 1 <= len(phones) <= 16):
            raise ManagementError("This codeword verification requires the official app")
        choices = []
        seen = set()
        for phone in phones:
            if (not isinstance(phone, Mapping) or type(identifier := phone.get("id")) is not int
                or not 0 <= identifier <= 2**31 - 1 or identifier in seen
                or not isinstance(number := phone.get("phone"), str) or len(number) > 128
                or re.fullmatch(r"[+0-9 *xX•…()-]+", number) is None or len(digits := re.findall(r"[0-9]", number)) < 2):
                raise ManagementError("This codeword verification requires the official app")
            seen.add(identifier)
            choices.append((identifier, "".join(digits)))
        for width in range(2, 5):
            masked = tuple((identifier, "••••" + digits[-width:]) for identifier, digits in choices)
            if len({mask for _, mask in masked}) == len(masked):
                break
        else:
            raise ManagementError("Choose the destination in the official app")
        value = cls()
        value._request, value._hash, value._kind = request, otp_hash, kind
        value._choices = masked
        value._last_clock = current
        value._stage = "choose"
        return value

    @property
    def choices(self) -> dict[str, str]:
        return {str(index): mask for index, (_, mask) in enumerate(self._choices)}

    @property
    def sms_acknowledged(self) -> bool:
        return self._stage == "sent"

    def close(self) -> None:
        self._stage = "closed"
        self._request = None
        self._hash = ""
        self._kind = ""
        self._choices = ()

    def _require(self, request: CodewordRequest, *, now: float) -> None:
        if self._request is None:
            raise ManagementError(_EXPIRED)
        try:
            current = _clock(now)
            if not self._last_clock <= current < self._request.scope.deadline:
                raise ManagementError(_EXPIRED)
            self._last_clock = current
        except ManagementError:
            self.close()
            raise
        if self._stage == "closed" or request is not self._request:
            raise ManagementError(_EXPIRED)

    def start_send(self, request: CodewordRequest, choice: object, *, now: float) -> dict[str, Any]:
        self._require(request, now=now)
        if self._stage != "choose" or not isinstance(choice, str) or choice not in self.choices:
            raise ManagementError("Select an available phone for this codeword request")
        self._stage = "sending"
        return {"recordId": self._choices[int(choice)][0], "otpHash": self._hash}

    def mark_sent(self, request: CodewordRequest, *, now: float) -> None:
        self._require(request, now=now)
        if self._stage != "sending":
            raise ManagementError(_EXPIRED)
        self._stage = "sent"

    def start_confirmation(self, request: CodewordRequest, code: object, *, now: float) -> str:
        self._require(request, now=now)
        if self._stage != "sent" or not isinstance(code, str) or re.fullmatch(r"[0-9]{6,8}", code) is None:
            raise ManagementError("Enter the current SMS code for this codeword request")
        header = json.dumps({"type": self._kind, "token": code, "otpHash": self._hash})
        self.close()
        return header


@dataclass(frozen=True, repr=False)
class CodewordWriteAccepted:
    """A provider accepted the write; authoritative readback is still required."""


class CodewordVerificationRequired(ManagementError):
    """Private authorization for exactly one read or mutation request."""

    def __init__(self, verification: CodewordVerification) -> None:
        super().__init__("Verisure requires SMS for this private codeword request")
        self.verification = verification
