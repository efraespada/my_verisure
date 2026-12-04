import { html } from "lit";
import { keyed } from "lit/directives/keyed.js";
import { cardState } from "@vypdev/ha-ui/card-contracts";
import { buttonState } from "@vypdev/ha-ui/button-contracts";
import { activityEventDescription } from "./activity-event-description.js";
import { historyGroups, inboxSelections } from "./history.js";
import { historicalPhotoView } from "./historical-photo-view.js";

const messages = {
  en: {
    title: "Private activity and inbox", note: "Read one Verisure page at a time. Provider timestamps keep their reported form; the effective time zone is unverified.",
    activity: "Activity", inbox_ALARM: "Alarm inbox", inbox_EVENT: "Event inbox", counts: "Inbox counters", read: "Read", more: "Read next page", not_read: "Not read",
    unknown: "Unknown", pending: "Reading", unconfirmed: "Read unconfirmed", stale: "Read again for a current page", history: "Last confirmed read", received: "Last page received",
    empty: "No records in this page.", unnamed: "Untitled record", date: "Reported date", actor: "User", source: "Source", device: "Device", type: "Reported event", code: "Code",
    unread: "Unread", already_read: "Read", read_state: "Read state", body_missing: "Message body unavailable", scope: "Reading preserves the message's read state.",
    native: "News uses the official app's native transport. These categories and counters do not establish a complete mailbox.", count: "Reported unread", category: "Category",
    pages: "Page", position: "Offset", provenance: "Pages received", added: "new records", capped: "The collection limit was reached. Start another filtered read to continue exploring.",
    from: "Provider date from", to: "Provider date to", filters: "Filters for a new activity read", all: "All events", alarm_status: "Alarm state", powercuts: "Power cuts",
    warnings: "Warnings", media: "Images and video events", keys: "Keys and remotes", doorlocks: "Lock events", lastmonth: "With no dates, Verisure uses its last-month filter.",
    media_note: "Historical media reference", incident_note: "Reported incident reference",
    activity_export: "Download CSV (up to 300 events)",
    activity_export_unavailable: "The Activity CSV could not be downloaded.",
    activity_export_verification: "Verify access in the official Verisure app.",
    activity_export_paused: "Verisure is temporarily limiting requests.",
    activity_export_downloaded: "The Activity CSV was sent to your browser downloads.",
    activity_photo_open: "Open event photo", activity_photo_hide: "Hide event photo", activity_photo_description: "Historical event photo",
    activity_photo_unavailable: "The selected historical photo is unavailable.",
    activity_photo_verification: "Verify access in the official Verisure app.", activity_photo_paused: "Verisure is temporarily limiting requests.",
    activity_detections_open: "Open photo with detections",
    activity_detections_empty: "No detections reported for this photo.", activity_detections_unavailable: "Detections are unavailable for this photo.",
    inbox_mark_read: "Mark as read", inbox_mark_unread: "Mark as unread", inbox_read_review: "Inbox read state",
    inbox_confirm: "Confirm this change in Verisure", cancel: "Cancel", send: "Send SMS", phone: "Verification phone", otp: "Six-digit SMS code",
    verify: "Verify and save", inbox_read_input_invalid: "Check the selected option or code.",
    inbox_read_unavailable: "The private inbox is unavailable.", inbox_read_expired: "The inbox review has expired.",
    inbox_read_saved: "Verisure confirmed the read state.", inbox_read_accepted: "Verisure accepted the change. Read the inbox to confirm the read state.",
    inbox_read_unconfirmed: "The read state is unconfirmed. Read the message before retrying.", inbox_read_sms_sent: "Verisure acknowledged the SMS.",
    inbox_read_sms_unconfirmed: "The SMS send could not be confirmed.", inbox_read_intervention: "Complete verification in the official Verisure app.",
    inbox_read_paused: "Verisure paused operations. Try again later.", management_disabled: "Installation management is disabled.",
  },
  es: {
    title: "Actividad y buzón privados", note: "Consulta una página de Verisure cada vez. Las fechas conservan el formato publicado; la zona horaria efectiva no está verificada.",
    activity: "Actividad", inbox_ALARM: "Buzón de alarmas", inbox_EVENT: "Buzón de eventos", counts: "Contadores del buzón", read: "Consultar", more: "Consultar página siguiente", not_read: "Sin consultar",
    unknown: "Desconocido", pending: "Consultando", unconfirmed: "Lectura sin confirmar", stale: "Consulta de nuevo para obtener una página actual", history: "Última lectura confirmada", received: "Última página recibida",
    empty: "No hay registros en esta página.", unnamed: "Registro sin título", date: "Fecha publicada", actor: "Usuario", source: "Origen", device: "Dispositivo", type: "Evento informado", code: "Código",
    unread: "Sin leer", already_read: "Leído", read_state: "Estado de lectura", body_missing: "Cuerpo del mensaje no disponible", scope: "La consulta conserva el estado leído o sin leer del mensaje.",
    native: "Noticias usa el transporte nativo de la app oficial. Estas categorías y contadores no acreditan un buzón completo.", count: "Sin leer informados", category: "Categoría",
    pages: "Página", position: "Posición", provenance: "Páginas recibidas", added: "registros nuevos", capped: "Se ha alcanzado el límite de la colección. Inicia otra consulta con filtros para seguir explorando.",
    from: "Fecha del proveedor desde", to: "Fecha del proveedor hasta", filters: "Filtros para una nueva consulta de actividad", all: "Todos los eventos", alarm_status: "Estado de la alarma", powercuts: "Cortes de energía",
    warnings: "Avisos", media: "Eventos de imágenes y vídeo", keys: "Llaves y mandos", doorlocks: "Eventos de cerradura", lastmonth: "Sin fechas, Verisure utiliza su filtro del último mes.",
    media_note: "Referencia a medios históricos", incident_note: "Referencia a una incidencia informada",
    activity_export: "Descargar CSV (hasta 300 eventos)",
    activity_export_unavailable: "No se pudo descargar el CSV de actividad.",
    activity_export_verification: "Verifica el acceso en la app oficial de Verisure.",
    activity_export_paused: "Verisure está limitando temporalmente las consultas.",
    activity_export_downloaded: "El CSV de actividad se ha enviado a las descargas del navegador.",
    activity_photo_open: "Ver foto del evento", activity_photo_hide: "Ocultar foto del evento", activity_photo_description: "Foto histórica del evento",
    activity_photo_unavailable: "La foto histórica seleccionada no está disponible.",
    activity_photo_verification: "Verifica el acceso en la app oficial de Verisure.", activity_photo_paused: "Verisure está limitando temporalmente las consultas.",
    activity_detections_open: "Ver foto con detecciones",
    activity_detections_empty: "Verisure no informa de detecciones en esta foto.", activity_detections_unavailable: "Las detecciones de esta foto no están disponibles.",
    inbox_mark_read: "Marcar como leído", inbox_mark_unread: "Marcar como no leído", inbox_read_review: "Estado de lectura del buzón",
    inbox_confirm: "Confirmo el cambio en Verisure", cancel: "Cancelar", send: "Enviar SMS", phone: "Teléfono de verificación", otp: "Código SMS de seis dígitos",
    verify: "Verificar y guardar", inbox_read_input_invalid: "Comprueba la opción seleccionada o el código.",
    inbox_read_unavailable: "El buzón privado no está disponible.", inbox_read_expired: "La revisión del buzón ha caducado.",
    inbox_read_saved: "Verisure ha confirmado el estado de lectura.", inbox_read_accepted: "Verisure aceptó el cambio. Consulta el buzón para comprobar el estado de lectura.",
    inbox_read_unconfirmed: "El estado de lectura no está confirmado. Consulta el mensaje antes de repetir.", inbox_read_sms_sent: "Verisure ha confirmado el envío del SMS.",
    inbox_read_sms_unconfirmed: "No se ha podido confirmar el envío del SMS.", inbox_read_intervention: "Completa la verificación en la app oficial de Verisure.",
    inbox_read_paused: "Verisure ha pausado las operaciones. Inténtalo más tarde.", management_disabled: "La gestión de la instalación está desactivada.",
  },
};

export function historyView({ selected, model, language, formatTime, button, onRead, busy, scopeKey, inbox, onInboxEdit,
  photoTargets, photo, onPhoto, onPhotoHide, activityExport, exportStatus, onExport }) {
  if (!model.sources.length) return html``;
  const m = messages[language?.startsWith("es") ? "es" : "en"];
  const t = key => m[key] ?? m.unknown;
  const filters = observation => {
    const current = observation.current, query = current?.value.query;
    let groups = ["all"];
    if (query && query.signal_types[0] !== 0) {
      groups = Object.entries(historyGroups).filter(([, values]) => values.every(value => query.signal_types.includes(value))).map(([key]) => key);
      const combined = [...new Set(groups.flatMap(group => historyGroups[group]))].sort((a, b) => a - b);
      if (JSON.stringify(combined) !== JSON.stringify(query.signal_types)) groups = [];
    }
    return keyed(`${scopeKey}:${selected.entry_id}:${model.instance}:${current?.receipt ?? 0}`, html`<form class="history-filters" autocomplete="off" @submit=${event => {
      event.preventDefault();
      const form = event.currentTarget, values = new FormData(form), input = { groups: values.getAll("groups") };
      for (const key of ["date_from", "date_to"]) if (values.get(key)) input[key] = values.get(key);
      onRead("activity", input);
    }}>
      <fieldset ?disabled=${busy}><legend>${m.filters}</legend>
        <div class="history-dates"><label>${m.from}<input name="date_from" type="date" .value=${query?.date_from ?? ""} /></label>
          <label>${m.to}<input name="date_to" type="date" .value=${query?.date_to ?? ""} /></label></div>
        <p>${m.lastmonth}</p><div class="history-groups">${["all", ...Object.keys(historyGroups)].map(group => html`<label>
          <input type="checkbox" name="groups" value=${group} .checked=${groups.includes(group)} @change=${event => {
            if (!event.target.checked) return;
            const form = event.target.form;
            form.querySelectorAll('input[name="groups"]').forEach(input => {
              if (group === "all" && input.value !== "all" || group !== "all" && input.value === "all") input.checked = false;
            });
          }} />${t(group)}</label>`)}</div>
        <my-verisure-button-v1 type="submit" .disabled=${busy} .state=${buttonState({ label: m.read + " · " + m.activity, variant: "primary" })}></my-verisure-button-v1>
      </fieldset>
    </form>`);
  };
  const activityDetails = row => {
    const description = activityEventDescription(row.kind, language);
    const target = photoTargets?.get(row.reference);
    const opened = photo?.selection.reference === row.reference ? photo : null;
    const reading = opened?.rows;
    const detections = reading?.detections;
    const detectionStatus = { empty: m.activity_detections_empty, unavailable: m.activity_detections_unavailable,
      verification: m.activity_photo_verification, paused: m.activity_photo_paused };
    return html`<dl>
      <dt>${m.type}</dt><dd>${description ? html`${description} <small>(${m.code} ${row.kind})</small>` : row.kind ?? m.unknown}</dd>
      ${row.actor !== null ? html`<dt>${m.actor}</dt><dd>${row.actor}</dd>` : ""}
      ${row.device_name !== null ? html`<dt>${m.device}</dt><dd>${row.device_name}</dd>` : ""}
      ${row.source !== null ? html`<dt>${m.source}</dt><dd>${row.source}</dd>` : ""}
    </dl>
    ${target ? button(m.activity_photo_open, () => onPhoto(target), busy)
      : row.has_media === true ? html`<p>${m.media_note}</p>` : ""}
    ${target && selected.activity_photo_detections === true ? button(m.activity_detections_open, () => onPhoto(target, true), busy) : ""}
    ${opened ? html`
      ${button(m.activity_photo_hide, onPhotoHide)}
      ${opened.pending ? html`<p role="status">${m.pending}</p>` : ""}
      ${opened.error ? html`<p role="alert">${m[opened.error]}</p>` : ""}
      ${reading ? historicalPhotoView(reading.image, detections?.boxes ?? [], m.activity_photo_description, language) : ""}
      ${detections && detections.state !== "reported" ? html`<p role="status">${detectionStatus[detections.state]}</p>` : ""}
    ` : ""}
    ${row.incident_reported === true ? html`<p>${m.incident_note}</p>` : ""}`;
  };
  const records = (source, value, targets) => html`${!value.items.length ? html`<p>${m.empty}</p>` : ""}
    ${value.items.map(row => html`<article class="setting history-record">
      <h4>${row.title || m.unnamed}</h4>
      ${source.startsWith("inbox_") ? html`<p>${m.read_state}: ${row.unread === true ? m.unread : row.unread === false ? m.already_read : m.unknown}</p>
        <p class="history-body">${row.body ?? m.body_missing}</p>
        ${targets.has(row.reference) ? button(row.unread ? m.inbox_mark_read : m.inbox_mark_unread,
          () => onInboxEdit(source, targets.get(row.reference)), busy) : ""}` : activityDetails(row)}
      <p>${m.date}: ${row.occurred_at ?? m.unknown}</p>
    </article>`)}
    <details><summary>${m.provenance}</summary><ul>${value.pages_read.map(page => html`<li>${source === "activity" ? m.position : m.pages} ${source === "activity" ? page.position : page.position + 1}${formatTime(page.observed_at)} · ${page.added} ${m.added}</li>`)}</ul></details>
    ${value.capped ? html`<p role="status">${m.capped}</p>` : ""}`;
  return html`<section id="inbox-history" class="history" aria-label=${m.title}>
    <h2>${m.title}</h2><p>${m.note}</p><p>${m.native}</p>
    ${inboxForm(inbox, m, button)}
    <div class="grid">${model.sources.map(({ source, observation }) => {
      const record = observation.current ?? observation.history, value = record?.value;
      return html`<my-verisure-card-v1 .state=${cardState({ title: t(source), headingLevel: 3 })}>
        ${source === "activity" ? filters(observation) : button(m.read + " · " + t(source), () => onRead(source, {}), busy)}
        ${source === "activity" && activityExport ? html`
          ${button(m.activity_export, () => onExport(activityExport), busy)}
          ${exportStatus?.pending ? html`<p role="status">${m.pending}</p>` : ""}
          ${exportStatus?.error ? html`<p role="alert">${m[exportStatus.error]}</p>` : ""}
          ${exportStatus?.downloaded ? html`<p role="status">${m.activity_export_downloaded}</p>` : ""}
        ` : ""}
        ${observation.state !== "confirmed" ? html`<p role="status">${t(observation.state === "unknown" ? "not_read" : observation.state)}</p>` : ""}
        ${record ? html`<p><strong>${observation.current ? m.received : m.history}</strong>${formatTime(record.observed_at)}</p>` : ""}
        ${source.startsWith("inbox_") ? html`<p>${m.scope}</p>` : ""}
        ${value ? source === "counts" ? html`<p>${m.count}: ${value.reported_unread ?? m.unknown}</p><dl>${value.categories.map(row => html`<dt>${m["inbox_" + row.category] ?? row.category}</dt><dd>${row.unread ?? m.unknown}</dd>`)}</dl>` : records(source, value, inboxSelections(selected, model, source)) : ""}
        ${observation.next_cursor ? button(m.more + " · " + t(source), () => onRead(source, { cursor: observation.next_cursor }), busy) : ""}
      </my-verisure-card-v1>`;
    })}</div>
  </section>`;
}

function inboxForm(flow, m, button) {
  if (!flow) return "";
  const { entryId, step, busy, error, notice, message, date, options } = flow.state;
  const feedback = html`${error ? html`<p role="alert">${m[error]}</p>` : ""}
    ${notice ? html`<p role="status">${m[notice]}</p>` : ""}`;
  if (!entryId) return feedback;
  const action = step === "inbox_mark_read" || step === "inbox_mark_unread";
  const phone = step === "inbox_read_phone";
  const generation = flow.generation;
  return html`<section class="private" aria-label=${m.inbox_read_review}>
    <h3>${m.inbox_read_review}</h3>
    ${message ? html`<p><strong>${message}</strong></p>` : ""}
    ${date ? html`<p>${m.date} · ${date}</p>` : ""}
    ${feedback}
    ${step ? keyed(`${generation}:${step}`, html`<form autocomplete="off" @submit=${event => {
      event.preventDefault();
      const form = event.currentTarget, values = new FormData(form);
      form.reset();
      flow.submit(action ? { inbox_confirm: values.has("inbox_confirm") }
        : phone ? { phone_id: values.get("phone_id") } : { otp_code: values.get("otp_code") },
      { entry: entryId, generation, step });
    }}>
      <fieldset ?disabled=${busy}>
        ${action ? html`<label><input type="checkbox" name="inbox_confirm" required /> ${m.inbox_confirm}</label>`
          : phone ? html`<label>${m.phone}<select name="phone_id" required><option value=""></option>
              ${options.map(([id, label]) => html`<option value=${id}>${label}</option>`)}</select></label>`
            : html`<label>${m.otp}<input type="password" name="otp_code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required /></label>`}
        <my-verisure-button-v1 type="submit" .disabled=${busy} .state=${buttonState({
          label: action ? m[step] : phone ? m.send : m.verify, variant: "primary",
        })}></my-verisure-button-v1>
      </fieldset>
    </form>`) : ""}
    ${button(m.cancel, () => flow.cancel())}
  </section>`;
}
