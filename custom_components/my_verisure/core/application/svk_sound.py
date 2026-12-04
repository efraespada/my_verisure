"""Read and identify one keypad's reported sound levels."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re
from typing import Any, Protocol, TypedDict

from .device_inventory import physical_inventory, physical_reference
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


SVK_SOUND_UNAVAILABLE = "The Verisure keypad sound levels are unavailable"
SVK_SOUND_EXPIRED = "Read the current keypad sound levels again before editing"
_ZONE = re.compile(r"VV[0-9]{1,6}")
_SOUND_LEVELS = (62, 70, 77, 85)
_VOICE_LEVELS = (67, 75, 82, 90)


@dataclass(frozen=True, repr=False)
class SvkSoundTarget:
    reference: str
    zone: str
    serial: str | None


def _serial(value: object) -> str | None:
    return value if isinstance(value, str) and 0 < len(value) <= 128 and value.strip() and value.isprintable() else None


def svk_sound_targets(entry_id: str, installation_id: str, snapshot: Mapping[str, Any] | None) -> tuple[SvkSoundTarget, ...]:
    """Use the provider's actual zone and count collisions across active and inactive keypads."""
    detail = (snapshot or {}).get("detailed_installation")
    installation = detail.get("installation") if isinstance(detail, Mapping) else None
    if not isinstance(installation, Mapping) or installation.get("numinst") != installation_id:
        return ()
    rows = installation.get("devices")
    if not isinstance(rows, list):
        return ()
    keypads = [row for row in rows if isinstance(row, Mapping) and row.get("type") == "VV"]
    if len(keypads) > 64:
        return ()
    by_identity: dict[tuple[str, str, str], tuple[str, str | None]] = {}
    zones: Counter[str] = Counter()
    for row in keypads:
        zone = row.get("zone_id")
        if not isinstance(zone, str) or _ZONE.fullmatch(zone) is None:
            continue
        zones[zone] += 1
        service, identifier = row.get("id_service"), row.get("id")
        if isinstance(service, str) and isinstance(identifier, str):
            by_identity[service, "VV", identifier] = zone, _serial(row.get("serial_number"))
    targets = []
    for device in physical_inventory(snapshot, installation_id):
        identified = by_identity.get(device.identity)
        if identified is not None and device.active and zones[identified[0]] == 1:
            targets.append(SvkSoundTarget(physical_reference(entry_id, installation_id, device), *identified))
    return tuple(sorted(targets, key=lambda target: target.reference))


@dataclass(frozen=True, repr=False)
class SvkSoundScope:
    binding: str
    targets: tuple[SvkSoundTarget, ...]

    @classmethod
    def open(cls, context: ManagementContext, session: object, targets: tuple[SvkSoundTarget, ...]) -> SvkSoundScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "508" not in context.services
                or not context.capabilities or not targets or not isinstance(session, str) or not session):
            raise ManagementError(SVK_SOUND_UNAVAILABLE)
        roster = tuple((target.reference, target.zone, target.serial) for target in targets)
        material = ("svk-sound-v1", context.installation_id, context.panel, context.capabilities, session, roster)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), targets)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session, self.targets):
            raise ManagementError(SVK_SOUND_UNAVAILABLE)

    def target(self, reference: str) -> SvkSoundTarget:
        for target in self.targets:
            if target.reference == reference:
                return target
        raise ManagementError(SVK_SOUND_UNAVAILABLE)


class SvkSoundLevels(TypedDict):
    entry_exit: int | None
    general: int | None
    voice: int | None


class SvkSoundSettings(TypedDict):
    entry_exit: int
    general: int
    voice: int


class SvkSoundInput(TypedDict):
    beepsEntryExitFeedbackDb: int
    soundsDb: int
    voiceDb: int


class SvkSoundUnconfirmed(ManagementError):
    """The keypad may have changed and needs an independent read."""


@dataclass(frozen=True, repr=False)
class SvkSoundSnapshot:
    levels: SvkSoundLevels
    serial: str | None

    @property
    def editable(self) -> bool:
        return self.serial is not None and None not in self.levels.values()

    def fingerprint(self) -> str:
        return sha256(json.dumps([self.serial, self.levels], sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class SvkSoundReview:
    reference: str
    scope: SvkSoundScope
    target: str
    actor: str
    baseline: str
    deadline: float

    def require(self, scope: SvkSoundScope, target: str, actor: str, reference: str, now: float) -> None:
        if (scope != self.scope or target != self.target or actor != self.actor
                or now >= self.deadline or not compare_digest(reference, self.reference)):
            raise ManagementError(SVK_SOUND_EXPIRED)

    def variables(self, current: SvkSoundSnapshot, desired: SvkSoundSettings) -> SvkSoundInput:
        if current.fingerprint() != self.baseline or not current.editable:
            raise ManagementError(SVK_SOUND_EXPIRED)
        settings = svk_sound_settings(desired)
        return {"beepsEntryExitFeedbackDb": settings["entry_exit"], "soundsDb": settings["general"], "voiceDb": settings["voice"]}


class SvkSoundRepository(Protocol):
    async def svk_sound_levels(self, context: ManagementContext, scope: SvkSoundScope, reference: str,
                               guard: Callable[[], None]) -> SvkSoundSnapshot:
        ...

    async def change_svk_sound(self, context: ManagementContext, review: SvkSoundReview, desired: SvkSoundSettings,
                               guard: Callable[[], None]) -> tuple[SvkSoundSnapshot, bool]:
        ...


def _level(value: object, levels: tuple[int, ...]) -> int | None:
    return value if type(value) is int and value in levels else None


def svk_sound_settings(value: object) -> SvkSoundSettings:
    if not isinstance(value, Mapping) or value.keys() != {"entry_exit", "general", "voice"}:
        raise ManagementError("Choose all three keypad sound levels")
    entry_exit = _level(value["entry_exit"], _SOUND_LEVELS)
    general = _level(value["general"], _SOUND_LEVELS)
    voice = _level(value["voice"], _VOICE_LEVELS)
    if entry_exit is None or general is None or voice is None:
        raise ManagementError("Use a supported keypad sound level")
    return {"entry_exit": entry_exit, "general": general, "voice": voice}


def svk_sound_levels(payload: Mapping[str, object], target: SvkSoundTarget) -> SvkSoundLevels:
    if payload.get("zoneId") != target.zone or (target.serial is not None and payload.get("serialNumber") != target.serial):
        raise ManagementError(SVK_SOUND_UNAVAILABLE)
    return {
        "entry_exit": _level(payload.get("beepsEntryExitFeedbackDb"), _SOUND_LEVELS),
        "general": _level(payload.get("soundsDb"), _SOUND_LEVELS),
        "voice": _level(payload.get("voiceDb"), _VOICE_LEVELS),
    }


def svk_sound_snapshot(payload: Mapping[str, object], target: SvkSoundTarget) -> SvkSoundSnapshot:
    return SvkSoundSnapshot(svk_sound_levels(payload, target), _serial(payload.get("serialNumber")))
