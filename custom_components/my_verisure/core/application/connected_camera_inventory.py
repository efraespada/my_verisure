"""Private connected-camera metadata, independent of media and native sessions."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError


CAMERA_INVENTORY_UNAVAILABLE = "The Verisure connected camera inventory is unavailable"
_LIMIT = 64
_CAPABILITIES = {
    "INITIATE_STREAMING": "streaming",
    "VIEW_CAMERA_GALLERY": "gallery",
    "CONFIGURATION": "settings",
    "TAKE_SNAPSHOT": "snapshot",
    "BLACKLISTED": "streaming_blocked",
}
_SERIAL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}")
_FAMILIES = (
    ("samsung", "cameras"), ("photo_detector", "pir"), ("vc4", "vc4"), ("verisure", "verisure"),
    ("arlo_linked", "catalog"), ("arlo_installation", "custom"),
)


def _camera_types(context: ManagementContext) -> tuple[str, ...]:
    config = context.services["91"].get("generic_config")
    attributes = config.get("attributes") if isinstance(config, Mapping) else None
    if attributes is None:
        return ()
    if not isinstance(attributes, list) or len(attributes) > _LIMIT:
        raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)
    types = []
    for row in attributes:
        name = row.get("key") if isinstance(row, Mapping) else None
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or not name.isprintable():
            raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)
        types.append(name)
    return tuple(name for name in dict.fromkeys(types) if name != "VC4 Camera" or "Verisure Camera" not in types)


@dataclass(frozen=True, repr=False)
class CameraInventoryScope:
    binding: str
    camera_types: tuple[str, ...]

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> CameraInventoryScope:
        if (context.panel not in LEGACY_PANELS | PARTITION_PANELS or "91" not in context.services
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)
        camera_types = _camera_types(context)
        material = ("connected-camera-inventory-v1", context.installation_id, context.panel,
                    context.capabilities, camera_types, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest(), camera_types)

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)


class ConnectedCamera(TypedDict):
    alias: str | None
    brand: str | None
    model: str | None
    capabilities: dict[str, bool | None]


class CameraFamily(TypedDict):
    family: str
    cameras: list[ConnectedCamera] | None
    omitted: int


class CameraInventoryRepository(Protocol):
    async def connected_camera_inventory(
        self, context: ManagementContext, scope: CameraInventoryScope, guard: Callable[[], None],
    ) -> list[CameraFamily]:
        ...


def _literal(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value) > 128 or not value.isprintable():
        return None
    return value


def _capabilities(payload: object) -> dict[str, bool | None]:
    result: dict[str, bool | None] = dict.fromkeys(_CAPABILITIES.values())
    if not isinstance(payload, list) or len(payload) > _LIMIT:
        return result
    seen = set()
    for row in payload:
        if not isinstance(row, Mapping):
            continue
        name = row.get("name")
        if not isinstance(name, str) or name not in _CAPABILITIES:
            continue
        flag = row.get("enabled")
        result[_CAPABILITIES[name]] = flag if type(flag) is bool and name not in seen else None
        seen.add(name)
    return result


def _identity(family: str, row: Mapping[str, object]) -> tuple[str, ...] | None:
    fields = ("type", "deviceId") if family == "photo_detector" else ("serial",)
    values = tuple(row.get(field) for field in fields)
    if not all(isinstance(value, str) and _SERIAL.fullmatch(value) for value in values):
        return None
    return tuple(str(value).upper() for value in values)


def _family(family: str, payload: object) -> CameraFamily:
    if not isinstance(payload, list) or len(payload) > _LIMIT:
        return {"family": family, "cameras": None, "omitted": 0}
    candidates: list[tuple[tuple[str, ...], ConnectedCamera]] = []
    for row in payload:
        if not isinstance(row, Mapping) or (identity := _identity(family, row)) is None:
            continue
        candidates.append((identity, {
            "alias": _literal(row.get("alias")), "brand": _literal(row.get("brand")),
            "model": _literal(row.get("model")) or _literal(row.get("type")),
            "capabilities": _capabilities(row.get("config")),
        }))
    counts = Counter(identity for identity, _ in candidates)
    cameras = [camera for identity, camera in candidates if counts[identity] == 1]
    return {"family": family, "cameras": cameras, "omitted": len(payload) - len(cameras)}


def camera_inventory(payload: Mapping[str, object]) -> list[CameraFamily]:
    """Keep confirmed empty families separate from unreported data."""
    arlo = payload.get("arlo")
    arlo_rows = arlo if isinstance(arlo, Mapping) else {}
    return [_family(family, (arlo_rows if family.startswith("arlo_") else payload).get(field))
            for family, field in _FAMILIES]
