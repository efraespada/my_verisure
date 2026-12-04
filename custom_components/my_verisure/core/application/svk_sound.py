"""Read and identify one keypad's reported sound levels."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Any, Protocol, TypedDict

from .device_inventory import physical_inventory, physical_reference
from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


SVK_SOUND_UNAVAILABLE = "The Verisure keypad sound levels are unavailable"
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


class SvkSoundRepository(Protocol):
    async def svk_sound_levels(self, context: ManagementContext, scope: SvkSoundScope, reference: str,
                               guard: Callable[[], None]) -> SvkSoundLevels:
        ...


def _level(value: object, levels: tuple[int, ...]) -> int | None:
    return value if type(value) is int and value in levels else None


def svk_sound_levels(payload: Mapping[str, object], target: SvkSoundTarget) -> SvkSoundLevels:
    if payload.get("zoneId") != target.zone or (target.serial is not None and payload.get("serialNumber") != target.serial):
        raise ManagementError(SVK_SOUND_UNAVAILABLE)
    return {
        "entry_exit": _level(payload.get("beepsEntryExitFeedbackDb"), _SOUND_LEVELS),
        "general": _level(payload.get("soundsDb"), _SOUND_LEVELS),
        "voice": _level(payload.get("voiceDb"), _VOICE_LEVELS),
    }
