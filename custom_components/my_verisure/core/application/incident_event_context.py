"""Project official incident templates without publishing provider identifiers."""

from collections.abc import Mapping
from typing import TypedDict

_EVENT_KINDS = {
    "F1-DX": "disarmed",
    "F1-DX-FAST-MYVERISURE": "disarmed",
    "F1-Intrusion": "intrusion_signal",
    "F1-Imagen-Fotodetector": "camera_detection",
    "F3-Imagen-Informe": "camera_report",
    "F1-Wifi-Sensing": "wifi_sensing",
    "F2-Contacts-round": "contact_round",
    "F2-Verify-1": "verification",
    "F2-Verify-2": "verification",
    "F2-Close-Incident": "closed",
    "F3-Guardian": "guard_service",
    "F3-Police": "police",
    "F3-Incoming": "incoming_contact",
    "F1-Contingencia": "cancelled",
    "F1-Cancel-Confia": "cancelled",
    "F2-Cancelacion": "cancelled",
    "F2-Cancel-FLS": "cancelled",
    "F3-Cancelacion": "cancelled",
    "F1-CEXITO": "remained_armed",
    "F2-No-locali": "contacts_unreached",
    "F2-No-locali-FB1": "authorized_person_reported",
    "F2-No-locali-FB2": "animal_reported",
    "F2-No-locali-FB3": "opening_reported",
    "F2-Ocupacion": "occupancy",
    "F3-Client": "authorized_person_en_route",
    "F3-Client-DESPCLI": "authorized_person_en_route",
    "F3-Client-GESTCLI": "authorized_person_checking",
    "F3-ZV-Shoot": "zerovision",
    "F3-Cancelacion-Real": "confirmed_intrusion",
    "PresenseAnalysis": "risk_assessment",
    "NoMovementDetected": "no_movement_detected",
    "Inmediate24h": "movement_detected",
    "CorrectVerificationEvent": "guard_verification",
}
_VERIFICATION_METHOD = {"F2-Verify-1": "panel", "F2-Verify-2": "landline"}
_CONTACT_POSITION = {str(code): code - 19 for code in range(20, 26)}

# Each pair contains the public category and a Spanish substitution for reports.
USER_DEVICE_CODES = {
    "RR": ("remote", "mando"), "PC": ("pin", "código PIN"), "TI": ("tag", "llave"),
    "BT": ("remote_button", "botón del mando"), "HF": ("hands_free_remote", "mando manos libres"),
    "CU": ("control_panel", "panel de control"),
}
INTERFACE_CODES = {
    "KF": ("remote", "mando"), "TI": ("tag_reader", "lector de llaves"), "KV": ("keypad", "teclado"),
    "VV": ("voice_keypad", "teclado con voz"), "RR": ("remote_request", "solicitud remota"),
    "UU": ("unknown", "interfaz desconocida"),
}
_ZONES = {
    **dict.fromkeys(("XR", "YR", "YS", "VR"), ("photo_detector", "fotodetector")),
    **dict.fromkeys(("CENT", "CE"), ("control_panel", "panel de control")),
    **dict.fromkeys(("SR", "MG"), ("seismic_detector", "detector sísmico")),
    **dict.fromkeys(("MC", "MR", "JS", "DDI"), ("magnetic_detector", "detector magnético")),
    **dict.fromkeys(("TI", "TO", "TR", "VK"), ("tag_reader", "lector de llaves")),
    **dict.fromkeys(("JX", "JZ", "J2", "J3"), ("sentinel", "Sentinel")),
    **dict.fromkeys(("YP", "XP", "PP", "MP", "QP"), ("perimeter_detector", "detector perimetral")),
    **dict.fromkeys(("FR", "FR5"), ("smoke_detector", "detector de humo")),
    "ZR": ("siren", "sirena"), "FG": ("zerovision", "ZeroVision"), "FX": ("nox", "Nox"),
    "B3": ("sos_button", "botón SOS"), "WR": ("water_detector", "detector de agua"),
    "V7": ("video_doorbell", "videoportero"), "VV": ("voice_keypad", "teclado con voz"), "KP": ("keypad", "teclado"),
    "VT": ("smart_dot", "Smart Dot"), "DR": ("lock", "cerradura"), "QR": ("indoor_detector", "detector de interior"),
    "SP": ("sensing_plug", "enchufe sensor"),
}


class IncidentEventContext(TypedDict, total=False):
    credential: str
    interface: str
    device_family: str
    entry_delay: bool
    contact_position: int
    verification_method: str


def incident_zone_family(code: str) -> tuple[str, str] | None:
    """Use the official family lookup with a positive two-digit slot removed."""
    suffix = code[-2:]
    family = code[:-2] if suffix.isascii() and suffix.isdecimal() and int(suffix) else code
    return _ZONES.get(family)


def incident_event_context(row: Mapping[str, object], template: object) -> tuple[str, IncidentEventContext]:
    """Show only context whose meaning follows from this exact event template."""
    if not isinstance(template, str):
        return "other", {}
    context: IncidentEventContext = {}
    if template == "F1-DX":
        device, interface = row.get("userDeviceType"), row.get("interfaceType")
        if isinstance(device, str) and device in USER_DEVICE_CODES:
            context["credential"] = USER_DEVICE_CODES[device][0]
        if isinstance(interface, str) and interface in INTERFACE_CODES:
            context["interface"] = INTERFACE_CODES[interface][0]
    elif template == "F1-DX-FAST-MYVERISURE":
        context["interface"] = "my_verisure"
    elif template == "F1-Intrusion":
        zone = row.get("zone")
        if isinstance(zone, str) and (family := incident_zone_family(zone)) is not None:
            context["device_family"] = family[0]
        if row.get("modeDev") == "E_retardado":
            context["entry_delay"] = True
    elif template == "F2-Contacts-round":
        event = row.get("eventId")
        if isinstance(event, (int, str)) and (position := _CONTACT_POSITION.get(str(event))) is not None:
            context["contact_position"] = position
    elif template in _VERIFICATION_METHOD:
        context["verification_method"] = _VERIFICATION_METHOD[template]
    return _EVENT_KINDS.get(template, "other"), context
