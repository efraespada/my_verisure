import { record } from "./private-rest-flow.js";

const kinds = {
  disarmed: ["System disarmed", "Sistema desconectado"],
  intrusion_signal: ["Intrusion signal", "Señal de intrusión"],
  camera_detection: ["Camera detection", "Detección de cámara"],
  camera_report: ["Camera image in report", "Imagen de cámara en el informe"],
  wifi_sensing: ["Wi-Fi sensing", "Detección por Wi-Fi"],
  contact_round: ["Contact round", "Ronda de contactos"],
  verification: ["Verification", "Verificación"],
  closed: ["Incident closed", "Incidencia cerrada"],
  guard_service: ["Guard service requested", "Servicio de vigilante solicitado"],
  police: ["Police notified", "Policía avisada"],
  incoming_contact: ["Incoming contact", "Contacto entrante"],
  cancelled: ["Alarm signal cancelled", "Señal de alarma cancelada"],
  remained_armed: ["System remained armed", "El sistema siguió conectado"],
  contacts_unreached: ["Contacts did not answer", "Los contactos no respondieron"],
  authorized_person_reported: ["Authorized person reported", "Presencia de una persona autorizada comunicada"],
  animal_reported: ["Animal reported", "Presencia de un animal comunicada"],
  opening_reported: ["Open door or window reported", "Apertura de una puerta o ventana comunicada"],
  occupancy: ["Occupancy", "Ocupación"],
  authorized_person_en_route: ["Authorized person on the way", "Persona autorizada en camino"],
  authorized_person_checking: ["Authorized person checking", "Comprobación por una persona autorizada"],
  zerovision: ["ZeroVision activated", "ZeroVision activado"],
  confirmed_intrusion: ["Intrusion confirmed", "Intrusión confirmada"],
  risk_assessment: ["Risk assessment", "Evaluación de riesgo"],
  no_movement_detected: ["No movement detected", "Sin movimiento detectado"],
  movement_detected: ["Movement detected", "Movimiento detectado"],
  guard_verification: ["Guard verification", "Verificación del vigilante"],
  other: ["Other event", "Otro suceso"],
};

const contextFields = {
  disarmed: {
    credential: {
      remote: ["Used a remote", "Usó un mando"], pin: ["Used a PIN", "Usó un PIN"],
      tag: ["Used a key tag", "Usó una llave"], remote_button: ["Used the remote button", "Usó el botón del mando"],
      hands_free_remote: ["Used a hands-free remote", "Usó un mando manos libres"],
      control_panel: ["Used the control panel", "Usó el panel de control"],
    },
    interface: {
      remote: ["From a remote", "Desde un mando"], tag_reader: ["From a key reader", "Desde un lector de llaves"],
      keypad: ["From a keypad", "Desde un teclado"], voice_keypad: ["From a voice keypad", "Desde un teclado con voz"],
      remote_request: ["By remote request", "Por solicitud remota"], unknown: ["Unknown interface", "Interfaz desconocida"],
      my_verisure: ["From My Verisure", "Desde My Verisure"],
    },
  },
  intrusion_signal: {
    device_family: {
      photo_detector: ["Photo detector", "Fotodetector"], control_panel: ["Control panel", "Panel de control"],
      seismic_detector: ["Seismic detector", "Detector sísmico"], magnetic_detector: ["Magnetic detector", "Detector magnético"],
      tag_reader: ["Key reader", "Lector de llaves"], sentinel: ["Sentinel", "Sentinel"],
      perimeter_detector: ["Perimeter detector", "Detector perimetral"], smoke_detector: ["Smoke detector", "Detector de humo"],
      siren: ["Siren", "Sirena"], zerovision: ["ZeroVision", "ZeroVision"], nox: ["Nox", "Nox"],
      sos_button: ["SOS button", "Botón SOS"], water_detector: ["Water detector", "Detector de agua"],
      video_doorbell: ["Video doorbell", "Videoportero"], voice_keypad: ["Voice keypad", "Teclado con voz"],
      keypad: ["Keypad", "Teclado"], smart_dot: ["Smart Dot", "Smart Dot"], lock: ["Lock", "Cerradura"],
      indoor_detector: ["Indoor detector", "Detector de interior"], sensing_plug: ["Sensing plug", "Enchufe sensor"],
    },
    entry_delay: ["Entry delay", "Retardo de entrada"],
  },
  contact_round: { contact_position: ["Contact", "Contacto"] },
  verification: {
    verification_method: { panel: ["Call to the control panel", "Llamada al panel de control"], landline: ["Call to the landline", "Llamada al teléfono fijo"] },
  },
};

export const incidentKinds = new Set(Object.keys(kinds));

export function validIncidentContext(kind, context) {
  if (!record(context) || !Object.hasOwn(contextFields, kind)) return false;
  const fields = contextFields[kind];
  const entries = Object.entries(context);
  return entries.length > 0 && entries.every(([name, value]) => {
    if (!Object.hasOwn(fields, name)) return false;
    if (name === "contact_position") return Number.isInteger(value) && value >= 1 && value <= 6;
    if (name === "entry_delay") return value === true;
    return typeof value === "string" && Object.hasOwn(fields[name], value);
  });
}

export function incidentEventText(event, language) {
  const locale = language?.startsWith("es") ? 1 : 0;
  const labels = [kinds[event.kind][locale]];
  for (const [name, value] of Object.entries(event.context ?? {})) {
    const words = contextFields[event.kind][name];
    if (name === "contact_position") labels.push(`${words[locale]} ${value}`);
    else if (name === "entry_delay") labels.push(words[locale]);
    else labels.push(words[value][locale]);
  }
  return labels.join(" · ");
}
