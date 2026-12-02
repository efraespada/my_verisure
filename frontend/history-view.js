import { html } from "lit";
import { keyed } from "lit/directives/keyed.js";
import { cardState } from "@vypdev/ha-ui/card-contracts";
import { buttonState } from "@vypdev/ha-ui/button-contracts";
import { historyGroups } from "./history.js";

const messages = {
  en: {
    title: "Private activity and inbox", note: "Read one Verisure page at a time. Provider timestamps keep their reported form; the effective time zone is unverified.",
    activity: "Activity", inbox_ALARM: "Alarm inbox", inbox_EVENT: "Event inbox", counts: "Inbox counters", read: "Read", more: "Read next page", not_read: "Not read",
    unknown: "Unknown", pending: "Reading", unconfirmed: "Read unconfirmed", stale: "Read again for a current page", history: "Last confirmed read", received: "Last page received",
    empty: "No records in this page.", unnamed: "Untitled record", date: "Reported date", actor: "User", source: "Source", device: "Device", type: "Reported event type",
    unread: "Unread", already_read: "Read", read_state: "Read state", body_missing: "Message body unavailable", scope: "Reading preserves the message's read state.",
    native: "News uses the official app's native transport. These categories and counters do not establish a complete mailbox.", count: "Reported unread", category: "Category",
    pages: "Page", position: "Offset", provenance: "Pages received", added: "new records", capped: "The collection limit was reached. Start another filtered read to continue exploring.",
    from: "Provider date from", to: "Provider date to", filters: "Filters for a new activity read", all: "All events", alarm_status: "Alarm state", powercuts: "Power cuts",
    warnings: "Warnings", media: "Images and video events", keys: "Keys and remotes", doorlocks: "Lock events", lastmonth: "With no dates, Verisure uses its last-month filter.",
    media_note: "Historical media reference", incident_note: "Reported incident reference",
  },
  es: {
    title: "Actividad y buzón privados", note: "Consulta una página de Verisure cada vez. Las fechas conservan el formato publicado; la zona horaria efectiva no está verificada.",
    activity: "Actividad", inbox_ALARM: "Buzón de alarmas", inbox_EVENT: "Buzón de eventos", counts: "Contadores del buzón", read: "Consultar", more: "Consultar página siguiente", not_read: "Sin consultar",
    unknown: "Desconocido", pending: "Consultando", unconfirmed: "Lectura sin confirmar", stale: "Consulta de nuevo para obtener una página actual", history: "Última lectura confirmada", received: "Última página recibida",
    empty: "No hay registros en esta página.", unnamed: "Registro sin título", date: "Fecha publicada", actor: "Usuario", source: "Origen", device: "Dispositivo", type: "Tipo de evento publicado",
    unread: "Sin leer", already_read: "Leído", read_state: "Estado de lectura", body_missing: "Cuerpo del mensaje no disponible", scope: "La consulta conserva el estado leído o sin leer del mensaje.",
    native: "Noticias usa el transporte nativo de la app oficial. Estas categorías y contadores no acreditan un buzón completo.", count: "Sin leer informados", category: "Categoría",
    pages: "Página", position: "Posición", provenance: "Páginas recibidas", added: "registros nuevos", capped: "Se ha alcanzado el límite de la colección. Inicia otra consulta con filtros para seguir explorando.",
    from: "Fecha del proveedor desde", to: "Fecha del proveedor hasta", filters: "Filtros para una nueva consulta de actividad", all: "Todos los eventos", alarm_status: "Estado de la alarma", powercuts: "Cortes de energía",
    warnings: "Avisos", media: "Eventos de imágenes y vídeo", keys: "Llaves y mandos", doorlocks: "Eventos de cerradura", lastmonth: "Sin fechas, Verisure utiliza su filtro del último mes.",
    media_note: "Referencia a medios históricos", incident_note: "Referencia a una incidencia informada",
  },
};

export function historyView({ selected, model, language, formatTime, button, onRead, busy, scopeKey }) {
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
  const records = (source, value) => html`${!value.items.length ? html`<p>${m.empty}</p>` : ""}
    ${value.items.map(row => html`<article class="setting history-record">
      <h4>${row.title || m.unnamed}</h4>
      ${source.startsWith("inbox_") ? html`<p>${m.read_state}: ${row.unread === true ? m.unread : row.unread === false ? m.already_read : m.unknown}</p>
        <p class="history-body">${row.body ?? m.body_missing}</p>` : html`<dl>
          <dt>${m.type}</dt><dd>${row.kind ?? m.unknown}</dd>
          ${row.actor !== null ? html`<dt>${m.actor}</dt><dd>${row.actor}</dd>` : ""}
          ${row.device_name !== null ? html`<dt>${m.device}</dt><dd>${row.device_name}</dd>` : ""}
          ${row.source !== null ? html`<dt>${m.source}</dt><dd>${row.source}</dd>` : ""}
        </dl>${row.has_media === true ? html`<p>${m.media_note}</p>` : ""}${row.incident_reported === true ? html`<p>${m.incident_note}</p>` : ""}`}
      <p>${m.date}: ${row.occurred_at ?? m.unknown}</p>
    </article>`)}
    <details><summary>${m.provenance}</summary><ul>${value.pages_read.map(page => html`<li>${source === "activity" ? m.position : m.pages} ${source === "activity" ? page.position : page.position + 1}${formatTime(page.observed_at)} · ${page.added} ${m.added}</li>`)}</ul></details>
    ${value.capped ? html`<p role="status">${m.capped}</p>` : ""}`;
  return html`<section class="history" aria-label=${m.title}>
    <h2>${m.title}</h2><p>${m.note}</p><p>${m.native}</p><div class="grid">${model.sources.map(({ source, observation }) => {
      const record = observation.current ?? observation.history, value = record?.value;
      return html`<my-verisure-card-v1 .state=${cardState({ title: t(source), headingLevel: 3 })}>
        ${source === "activity" ? filters(observation) : button(m.read + " · " + t(source), () => onRead(source, {}), busy)}
        ${observation.state !== "confirmed" ? html`<p role="status">${t(observation.state === "unknown" ? "not_read" : observation.state)}</p>` : ""}
        ${record ? html`<p><strong>${observation.current ? m.received : m.history}</strong>${formatTime(record.observed_at)}</p>` : ""}
        ${source.startsWith("inbox_") ? html`<p>${m.scope}</p>` : ""}
        ${value ? source === "counts" ? html`<p>${m.count}: ${value.reported_unread ?? m.unknown}</p><dl>${value.categories.map(row => html`<dt>${m["inbox_" + row.category] ?? row.category}</dt><dd>${row.unread ?? m.unknown}</dd>`)}</dl>` : records(source, value) : ""}
        ${observation.next_cursor ? button(m.more + " · " + t(source), () => onRead(source, { cursor: observation.next_cursor }), busy) : ""}
      </my-verisure-card-v1>`;
    })}</div>
  </section>`;
}
