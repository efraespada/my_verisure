"""Prepare the Spanish occupancy report request from an observed incident."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import re

from .management import PARTITION_PANELS, ManagementError

OCCUPANCY_EVENT = "F2-Ocupacion"
OCCUPANCY_REPORT_UNAVAILABLE = "The Verisure occupancy report is unavailable"
_IMAGE_REPORT = "F3-Imagen-Informe"
_IMAGE_VALIDATED = "F3-Imagen-Validada"
_INTRUSION = "F1-Intrusion"
_DISARM = "F1-DX"
_CANCEL = frozenset({"F2-Cancelacion", "F2-Cancel-FLS", "F3-Cancelacion"})
_RESPONDERS = frozenset({"F3-Guardian", "F3-Police"})
_CANCELLATION_TEXT = ("Alarma cancelada", "La central cerró la señal de alarma.")
_CLIENT_TEXT = ("Persona autorizada en camino", "Se avisó a %CONTACTNAME%.")
_DESCRIPTIONS = {
    "F1-Cancel-Confia": _CANCELLATION_TEXT,
    "F1-Contingencia": _CANCELLATION_TEXT,
    **dict.fromkeys(_CANCEL, _CANCELLATION_TEXT),
    "F1-DX-FAST-MYVERISURE": ("Alarma desactivada", "Desactivación desde My Verisure."),
    "F1-Imagen-Fotodetector": ("Imagen del fotodetector", "Se recibió una imagen para verificar la alarma."),
    "PresenseAnalysis": ("Evaluación de riesgo", "Se analizaron las señales mediante inteligencia artificial."),
    _INTRUSION: ("Señal de intrusión", "Origen de la señal en %AREA%, detector %ZONE%."),
    "F1-CEXITO": ("La alarma sigue activa", "Se mantuvo el modo de conexión."),
    "NoMovementDetected": ("Sin movimiento", "El seguimiento de la alarma sigue activo."),
    "Inmediate24h": ("Detección de movimiento", "Un detector registró movimiento."),
    "F2-Verify-1": ("Comprobación por el panel", "Se hizo una llamada de verificación al panel de alarma."),
    "F2-Verify-2": ("Comprobación por teléfono", "Se llamó al teléfono fijo de la instalación."),
    "F2-Contacts-round": ("Contacto con %CONTACTNAME%", "Se llamó al contacto %CONTACTNUMBER%."),
    "F2-No-locali": ("Sin contacto", "No se consiguió localizar a los contactos."),
    "F2-No-locali-FB1": ("Presencia autorizada", "%CONTACTNAME% confirmó la presencia de una persona autorizada."),
    "F2-No-locali-FB2": ("Aviso de mascota", "%CONTACTNAME% indicó que había una mascota."),
    "F2-No-locali-FB3": ("Puerta o ventana abierta", "%CONTACTNAME% comunicó la apertura por teléfono."),
    "F3-Guardian": ("Servicio de vigilancia", "Se solicitó la intervención del servicio de vigilancia."),
    "F3-Police": ("Aviso policial", "Se avisó a la policía."),
    "F3-Client": _CLIENT_TEXT,
    "F3-Client-DESPCLI": _CLIENT_TEXT,
    "F3-Client-GESTCLI": ("Gestión del cliente", "El cliente se hizo cargo de la comprobación."),
    "F3-ZV-Shoot": ("ZeroVision", "Se activó ZeroVision durante la incidencia."),
    "F3-Cancelacion-Real": ("Intrusión confirmada", ""),
    "F3-Incoming": ("Llamada recibida", ""),
    _IMAGE_REPORT: ("Imagen de la incidencia", "Se incorporó una imagen al informe."),
    "CorrectVerificationEvent": ("Comprobación del vigilante", "El vigilante no observó señales de intrusión."),
    "F1-Wifi-Sensing": ("Detección Wi-Fi", "Un especialista está revisando las señales Wi-Fi."),
}
_USER_DEVICE = {
    "RR": "mando", "PC": "código PIN", "TI": "llave", "BT": "botón del mando",
    "HF": "mando manos libres", "CU": "panel de control",
}
_INTERFACE = {
    "KF": "mando", "TI": "lector de llaves", "KV": "teclado", "VV": "teclado con voz",
    "RR": "solicitud remota", "UU": "interfaz desconocida",
}
_ZONES = {
    **dict.fromkeys(("XR", "YR", "YS", "VR"), "fotodetector"),
    **dict.fromkeys(("CENT", "CE"), "panel de control"),
    **dict.fromkeys(("SR", "MG"), "detector sísmico"),
    **dict.fromkeys(("MC", "MR", "JS", "DDI"), "detector magnético"),
    **dict.fromkeys(("TI", "TO", "TR", "VK"), "lector de llaves"),
    **dict.fromkeys(("JX", "JZ", "J2", "J3"), "Sentinel"),
    **dict.fromkeys(("YP", "XP", "PP", "MP", "QP"), "detector perimetral"),
    **dict.fromkeys(("FR", "FR5"), "detector de humo"),
    "ZR": "sirena", "FG": "ZeroVision", "FX": "Nox", "B3": "botón SOS",
    "WR": "detector de agua", "V7": "videoportero", "VV": "teclado con voz", "KP": "teclado",
    "VT": "Smart Dot", "DR": "cerradura", "QR": "detector de interior", "SP": "enchufe sensor",
}


@dataclass(frozen=True, repr=False)
class _Description:
    template: str
    title: str
    body: str
    interface: str = ""

    def variables(self) -> dict[str, object]:
        value: dict[str, object] = {"template": self.template, "title": self.title, "body": self.body}
        if self.interface:
            value["interfaceTypes"] = [self.interface]
        return value


@dataclass(frozen=True, repr=False)
class OccupancyReport:
    """Immutable application request, without names or provider account details."""

    number: int
    descriptions: tuple[_Description, ...]
    labels: tuple[tuple[str, tuple[tuple[str, str], ...]], ...]

    def variables(self) -> dict[str, object]:
        result: dict[str, object] = {
            "incidenceNumber": self.number, "eventType": OCCUPANCY_EVENT,
            "input": [description.variables() for description in self.descriptions],
        }
        if self.labels:
            result["labelsInput"] = {
                group: [{"code": code, "text": text} for code, text in entries] for group, entries in self.labels
            }
        return result


def _image_time(row: Mapping[str, object]) -> int:
    value = row.get("date") or row.get("incidenceDate")
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}", value):
        return int(value)
    return 0


def _disarmed(
    row: Mapping[str, object], partitioned: bool, labels: dict[str, dict[str, str]],
) -> _Description:
    device, interface = row.get("userDeviceType"), row.get("interfaceType")
    if isinstance(device, str) and device in _USER_DEVICE:
        labels.setdefault("USERDEVICETYPE", {})[device] = _USER_DEVICE[device]
    if isinstance(interface, str) and interface in _INTERFACE:
        labels.setdefault("INTERFACETYPE", {})[interface] = _INTERFACE[interface]
    selected = ""
    if partitioned:
        actor = "%USERNAME%"
        interfaces = ("KF", "VV")
        if not row.get("userName"):
            labels.setdefault("USERNAME", {})["DEFAULT"] = "Usuario"
    else:
        actor = "%USERLABEL%"
        interfaces = ("TI", "KV")
    body = f"Desactivación mediante %USERDEVICETYPE% {actor}."
    if isinstance(interface, str) and interface in interfaces:
        selected = interface
        body = f"Desactivación mediante %USERDEVICETYPE% {actor} desde %INTERFACETYPE%."
    return _Description(_DISARM, "Alarma desactivada", body, selected)


def _descriptions(
    template: str, row: Mapping[str, object], partitioned: bool, responders: bool, labels: dict[str, dict[str, str]],
) -> tuple[_Description, ...]:
    if template == _DISARM:
        return (_disarmed(row, partitioned, labels),)
    title, body = _DESCRIPTIONS[template]
    event = _Description(template, title, body)
    if template == _INTRUSION:
        zone = row.get("zone")
        if isinstance(zone, str):
            suffix = zone[-2:]
            family = zone[:-2] if suffix.isascii() and suffix.isdecimal() and int(suffix) else zone
            if text := _ZONES.get(family):
                labels.setdefault("ZONE", {})[zone] = text
        presence = _Description("PresenseAnalysis", *_DESCRIPTIONS["PresenseAnalysis"])
        if row.get("modeDev") == "E_retardado":
            return (presence, event, _Description("Inmediate24h", *_DESCRIPTIONS["Inmediate24h"]))
        return (presence, event)
    if template == "F1-CEXITO":
        return (event, _Description("NoMovementDetected", *_DESCRIPTIONS["NoMovementDetected"]))
    if template in _CANCEL and responders:
        return (event, _Description("CorrectVerificationEvent", *_DESCRIPTIONS["CorrectVerificationEvent"]))
    return (event,)


def prepare_occupancy_report(
    number: int, rows: Sequence[Mapping[str, object]], panel: str,
) -> OccupancyReport | None:
    """Build the official event sequence and code groups from an identity-checked detail."""
    if type(number) is not int or not 1 <= number <= 2147483647 or len(rows) > 256:
        raise ManagementError(OCCUPANCY_REPORT_UNAVAILABLE)
    templates = [row.get("template") for row in rows]
    if OCCUPANCY_EVENT not in templates:
        return None
    responders = any(isinstance(template, str) and template in _RESPONDERS for template in templates)
    image_positions = [index for index, template in enumerate(templates) if template == _IMAGE_REPORT]
    image_positions.sort(key=lambda index: _image_time(rows[index]), reverse=True)
    visible_images = set(image_positions[:3]) if _IMAGE_VALIDATED in templates else set()
    labels: dict[str, dict[str, str]] = {}
    descriptions: dict[_Description, None] = {}
    for index in reversed(range(len(rows))):
        template = templates[index]
        if not isinstance(template, str) or template != _DISARM and template not in _DESCRIPTIONS:
            continue
        if template == _IMAGE_REPORT and index not in visible_images:
            continue
        for description in _descriptions(template, rows[index], panel in PARTITION_PANELS, responders, labels):
            descriptions.setdefault(description, None)
    return OccupancyReport(number, tuple(descriptions), tuple((group, tuple(entries.items())) for group, entries in labels.items()))
