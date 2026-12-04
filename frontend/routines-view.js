import { html } from "lit";
import { keyed } from "lit/directives/keyed.js";
import { cardState } from "@vypdev/ha-ui/card-contracts";
import { buttonState } from "@vypdev/ha-ui/button-contracts";
import { calendarDate, weekdays } from "./routines.js";

const messages = {
  en: {
    title: "Routines and reminders", note: "These programs run in Verisure. Time zone is unverified; the next occurrence is not calculated.",
    smart: "Smart Routines", legacy: "Panel routines", protect_me: "Conéctame reminders", door_lock: "Lock schedules",
    read: "Read", received: "Query received", history: "Last confirmed read", empty: "No configured programs in this source.",
    unknown: "Unknown", pending: "Reading or saving", unconfirmed: "Result unconfirmed", stale: "Read again to review the current programs", not_read: "Not read",
    unnamed: "Unnamed program", status: "Configured state", enabled: "Enabled", disabled: "Disabled", program: "Program", reminder: "Reminder",
    time: "Time", days: "Weekdays", no_days: "No weekdays", from: "Valid from", until: "Valid until", indefinite: "No end date", repeat: "Weekly repetition",
    yes: "Yes", no: "No", action: "Action or reminder condition", consent: "Consent in this read", accepted: "Recorded by Verisure", review: "Review in the official app",
    name: "New reminder name", confirm: "Change only this reminder's name, preserving its condition and schedule", save: "Save reminder name",
    activate: "Activate reminder", deactivate: "Deactivate reminder",
    confirm_activate: "Confirm activation of this reminder", confirm_deactivate: "Confirm deactivation of this reminder",
    activation_changed: "Reminder activation verified", historical_activation: "Last verified reminder activation",
    edit_schedule: "Edit schedule", save_schedule: "Save schedule", optional_end: "End date (optional)", confirm_schedule: "Confirm these dates, time and weekdays",
    schedule_changed: "Reminder schedule verified", historical_schedule: "Last verified reminder schedule",
    new_reminder: "New reminder", create_reminder: "Create reminder", confirm_creation: "Confirm creation of this reminder",
    reminder_name: "Reminder name", choose_condition: "Choose a condition", created: "Reminder creation verified", historical_creation: "Last verified reminder creation",
    creation_start: "The start date must be today or later and fall on a selected weekday.",
    delete_reminder: "Delete reminder", confirm_deletion: "Confirm permanent deletion in Verisure", delete_effect: "Verisure will permanently remove this reminder.",
    deleted: "Reminder deletion verified", historical_deletion: "Last verified reminder deletion",
    prealert: "Pre-alert", on_fly: "One-off override", cancelled: "Cancellation override", postponed: "Postponement override", postponement_value: "Reported postponement", no_value: "No value",
    activate_group: "Activate group", day_group: "Day", night_group: "Night", group_status: "Group state", confirm_group: "Confirm activation of these Verisure schedules",
    group_activated: "Smart Routine activation verified", historical_group_activation: "Last verified Smart Routine activation",
    activate_program: "Activate program", deactivate_program: "Deactivate program",
    confirm_activate_program: "Confirm that Verisure should run this program at the times shown",
    confirm_deactivate_program: "Confirm that Verisure should stop running this program",
    program_activation_verified: "Program activation verified", historical_program_activation: "Last verified program activation",
    edit_program: "Edit program", program_name: "Program name", save_program: "Save program",
    confirm_program_edit: "Confirm the program name and schedule shown",
    program_edit_verified: "Program details verified", historical_program_edit: "Last verified program edit",
    new_program: "New weekly program", create_program: "Create program", program_mode: "Arming mode", choose_program_mode: "Choose an alarm mode",
    confirm_create_program: "Confirm this program and its schedule", initial_program_activation: "Verisure may make the program active when you create it.",
    delete_program: "Delete program", program_delete_effect: "Verisure will permanently remove this program.",
    program_created: "Program creation verified", historical_program_creation: "Last verified program creation",
    program_deleted: "Program deletion verified", historical_program_deletion: "Last verified program deletion",
    preference: "Routine notifications", preference_note: "This provider setting changes notifications and preserves program activation and schedules.",
    failures: "Notify only failures", all: "Notify all routine results", changed: "Verified reminder name change", historical_change: "Last verified name change",
    weekday: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    condition_TOTAL: "Alarm differs from total mode", condition_PARCIAL: "Alarm differs from partial mode", condition_PERIMETRAL: "Alarm differs from perimeter mode",
    arm: "Arm total", partial: "Arm partial", arm_day: "Arm day mode", disarm: "Disarm", perimeter: "Arm perimeter", annex: "Arm annex", disarm_perimeter: "Disarm perimeter", disarm_annex: "Disarm annex", mode3: "Arm mode 3", mode4: "Arm mode 4",
  },
  es: {
    title: "Rutinas y avisos", note: "Estos programas se ejecutan en Verisure. La zona horaria no está verificada; no se calcula la próxima ejecución.",
    smart: "Smart Routines", legacy: "Rutinas del panel", protect_me: "Avisos de Conéctame", door_lock: "Horarios de cerradura",
    read: "Consultar", received: "Consulta recibida", history: "Última lectura confirmada", empty: "No hay programas configurados en esta fuente.",
    unknown: "Desconocido", pending: "Consultando o guardando", unconfirmed: "Resultado sin confirmar", stale: "Consulta de nuevo para ver los programas actuales", not_read: "Sin consultar",
    unnamed: "Programa sin nombre", status: "Estado configurado", enabled: "Activado", disabled: "Desactivado", program: "Programa", reminder: "Aviso",
    time: "Hora", days: "Días de la semana", no_days: "Sin días de la semana", from: "Válido desde", until: "Válido hasta", indefinite: "Sin fecha final", repeat: "Repetición semanal",
    yes: "Sí", no: "No", action: "Acción o condición del aviso", consent: "Consentimiento en esta lectura", accepted: "Registrado por Verisure", review: "Revisar en la app oficial",
    name: "Nuevo nombre del aviso", confirm: "Cambiar solo el nombre de este aviso, conservando su condición y horario", save: "Guardar nombre del aviso",
    activate: "Activar aviso", deactivate: "Desactivar aviso",
    confirm_activate: "Confirmar la activación de este aviso", confirm_deactivate: "Confirmar la desactivación de este aviso",
    activation_changed: "Activación del aviso verificada", historical_activation: "Última activación del aviso verificada",
    edit_schedule: "Editar horario", save_schedule: "Guardar horario", optional_end: "Fecha final (opcional)", confirm_schedule: "Confirmar estas fechas, hora y días",
    schedule_changed: "Horario del aviso verificado", historical_schedule: "Último horario del aviso verificado",
    new_reminder: "Nuevo aviso", create_reminder: "Crear aviso", confirm_creation: "Confirmar la creación de este aviso",
    reminder_name: "Nombre del aviso", choose_condition: "Elige una condición", created: "Creación del aviso verificada", historical_creation: "Última creación de aviso verificada",
    creation_start: "La fecha de inicio debe ser hoy o posterior y coincidir con uno de los días marcados.",
    delete_reminder: "Eliminar aviso", confirm_deletion: "Confirmar la eliminación definitiva en Verisure", delete_effect: "Verisure eliminará este aviso de forma definitiva.",
    deleted: "Eliminación del aviso verificada", historical_deletion: "Última eliminación de aviso verificada",
    prealert: "Preaviso", on_fly: "Cambio puntual", cancelled: "Cancelación temporal", postponed: "Aplazamiento", postponement_value: "Valor de aplazamiento informado", no_value: "Sin valor",
    activate_group: "Activar grupo", day_group: "Día", night_group: "Noche", group_status: "Estado del grupo", confirm_group: "Confirmar la activación de estos horarios en Verisure",
    group_activated: "Activación de Smart Routine verificada", historical_group_activation: "Última activación de Smart Routine verificada",
    activate_program: "Activar programa", deactivate_program: "Desactivar programa",
    confirm_activate_program: "Confirma que Verisure debe ejecutar este programa en el horario indicado",
    confirm_deactivate_program: "Confirma que Verisure debe dejar de ejecutar este programa",
    program_activation_verified: "Activación del programa verificada", historical_program_activation: "Última activación del programa verificada",
    edit_program: "Editar programa", program_name: "Nombre del programa", save_program: "Guardar programa",
    confirm_program_edit: "Confirma el nombre y el horario de este programa",
    program_edit_verified: "Datos del programa verificados", historical_program_edit: "Última edición del programa verificada",
    new_program: "Nuevo programa semanal", create_program: "Crear programa", program_mode: "Modo de armado", choose_program_mode: "Elige un modo de alarma",
    confirm_create_program: "Confirma este programa y su horario", initial_program_activation: "Al crear el programa, Verisure puede dejarlo activado.",
    delete_program: "Eliminar programa", program_delete_effect: "Verisure eliminará este programa de forma definitiva.",
    program_created: "Creación del programa verificada", historical_program_creation: "Última creación del programa verificada",
    program_deleted: "Eliminación del programa verificada", historical_program_deletion: "Última eliminación del programa verificada",
    preference: "Avisos de rutinas", preference_note: "Esta opción del proveedor cambia los avisos y conserva la activación y los horarios de los programas.",
    failures: "Avisar solo de fallos", all: "Avisar de todos los resultados", changed: "Cambio de nombre del aviso verificado", historical_change: "Último cambio de nombre verificado",
    weekday: ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"],
    condition_TOTAL: "La alarma no está en modo total", condition_PARCIAL: "La alarma no está en modo parcial", condition_PERIMETRAL: "La alarma no está en modo perimetral",
    arm: "Conectar total", partial: "Conectar parcial", arm_day: "Conectar modo día", disarm: "Desconectar", perimeter: "Conectar perímetro", annex: "Conectar anexo", disarm_perimeter: "Desconectar perímetro", disarm_annex: "Desconectar anexo", mode3: "Conectar modo 3", mode4: "Conectar modo 4",
  },
};
const actions = { ARM: "arm", DARM: "disarm", ARMNIGHT: "partial", ARMDAY: "arm_day", PERI: "perimeter", "00": "disarm", "01": "arm", "02": "partial", "03": "mode3", "04": "mode4", "20": "disarm_perimeter", "21": "perimeter", "30": "disarm_annex", "31": "annex" };
const combinedActions = {
  22: ["00", "20"], 23: ["01", "21"], 24: ["02", "21"], 25: ["03", "21"], 26: ["04", "21"],
  32: ["00", "30"], 33: ["01", "31"], 34: ["02", "31"], 35: ["03", "31"], 36: ["04", "31"],
  40: ["20", "30"], 41: ["21", "31"], 42: ["00", "20", "30"], 43: ["01", "21", "31"],
  44: ["02", "21", "31"], 45: ["03", "21", "31"], 46: ["04", "21", "31"],
};

export function routinesView({ selected, model, language, formatTime, button, onAction, busy, scopeKey }) {
  if (!model.sources.length) return html``;
  const m = messages[language?.startsWith("es") ? "es" : "en"], t = key => m[key] ?? m.unknown;
  const status = value => value === true ? m.enabled : value === false ? m.disabled : m.unknown;
  const bool = value => value === true ? m.yes : value === false ? m.no : m.unknown;
  const clock = value => typeof value === "string" && /^(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?$/.test(value) ? value : m.unknown;
  const details = (info, isReminder, showPrealert = false) => {
    const days = weekdays(info.days);
    const combined = Object.hasOwn(combinedActions, info.action) ? combinedActions[info.action] : null;
    const action = isReminder ? m["condition_" + info.action] : combined?.map(mode => m[actions[mode]]).join(", ") ?? m[actions[info.action]];
    return html`<dl class="routine-details">
      <dt>${m.status}</dt><dd>${status(info.active)}</dd>
      <dt>${m.action}</dt><dd>${action ?? m.unknown}</dd>
      <dt>${m.time}</dt><dd>${clock(info.time)}</dd>
      <dt>${m.days}</dt><dd>${days === null ? m.unknown : days.length ? days.map(index => m.weekday[index]).join(", ") : m.no_days}</dd>
      <dt>${m.from}</dt><dd>${calendarDate(info.startDate) ?? m.unknown}</dd>
      <dt>${m.until}</dt><dd>${info.endDate === null ? m.indefinite : calendarDate(info.endDate) ?? m.unknown}</dd>
      <dt>${m.repeat}</dt><dd>${bool(info.repeat)}</dd>
      ${showPrealert ? html`<dt>${m.prealert}</dt><dd>${bool(info.prenotification)}</dd>` : ""}
    </dl>`;
  };
  const receipt = observation => {
    const record = observation.current ?? observation.history;
    return html`<p><strong>${observation.current ? m.received : m.history}</strong>${record ? formatTime(record.observed_at) : ""}</p>`;
  };
  const timingFields = row => {
    const time = /^(\d{2}:\d{2})(?::00)?$/.exec(row?.time ?? "")?.[1] ?? "";
    return html`
      <label>${m.from}<input type="date" name="start" value=${calendarDate(row?.startDate) ?? ""} required ?disabled=${busy} /></label>
      <label>${m.optional_end}<input type="date" name="end" value=${calendarDate(row?.endDate) ?? ""} ?disabled=${busy} /></label>
      <label>${m.time}<input type="time" name="time" value=${time} required ?disabled=${busy} /></label>
      <fieldset class="routine-weekdays" ?disabled=${busy}>
        <legend>${m.days}</legend>
        ${m.weekday.map((day, index) => html`<label><input type="checkbox" name=${`day-${index}`} ?checked=${row?.days[index] === "1"} />${day}</label>`)}
      </fieldset>`;
  };
  const scheduleForm = (current, row = null, createProgram = false) => {
    const editing = row !== null, program = createProgram || !!row?.program_ref;
    const creation = current.value.creation, programRoster = current.value.program_roster;
    const label = program ? m.program_name : m.reminder_name;
    const options = createProgram ? programRoster.actions : creation?.conditions;
    return html`<details>
      <summary>${createProgram ? m.new_program : program ? m.edit_program : editing ? m.edit_schedule : m.new_reminder}</summary>
      <form class="routine-edit" autocomplete="off" @submit=${event => {
        event.preventDefault();
        const fields = event.currentTarget.elements;
        const value = name => fields.namedItem(name).value;
        const days = m.weekday.map((_, index) => fields.namedItem(`day-${index}`).checked ? "1" : "0").join("");
        const confirm = fields.namedItem("confirm");
        const input = { receipt: current.receipt,
          start_date: value("start"), end_date: value("end") || null, time: value("time"), days, confirm: confirm.checked };
        confirm.checked = false;
        if (createProgram) onAction("create_program", { ...input, name: value("name"), mode: value("condition"), roster: programRoster.state });
        else if (program) onAction("edit_program", { ...input, reference: row.program_ref, expected: row.program_state, name: value("name") });
        else if (editing) onAction("schedule", { ...input, reference: row.reminder_ref, expected: row.reminder_state });
        else onAction("create", { ...input, name: value("name"), condition: value("condition"), expected: creation.expected });
      }}>
        ${program || !editing ? html`
          <label>${label}<input name="name" .value=${row?.description ?? ""} maxlength="256" required autocomplete="off" ?disabled=${busy} /></label>
        ` : ""}
        ${!editing ? html`
          <label>${createProgram ? m.program_mode : m.action}<select name="condition" required ?disabled=${busy}>
            <option value="" disabled selected>${createProgram ? m.choose_program_mode : m.choose_condition}</option>
            ${options.map(condition => html`<option value=${condition}>${createProgram ? m[actions[condition]] : m["condition_" + condition]}</option>`)}
          </select></label>
          <p>${m.creation_start}</p>
          ${createProgram ? html`<p>${m.initial_program_activation}</p>` : ""}` : ""}
        ${timingFields(row)}
        <label><input name="confirm" type="checkbox" required ?disabled=${busy} />${createProgram ? m.confirm_create_program : program ? m.confirm_program_edit : editing ? m.confirm_schedule : m.confirm_creation}</label>
        <my-verisure-button-v1 type="submit" .disabled=${busy}
          .state=${buttonState({ label: createProgram ? m.create_program : program ? m.save_program : editing ? m.save_schedule : m.create_reminder, variant: "primary" })}></my-verisure-button-v1>
      </form>
    </details>`;
  };
  const deletionForm = (current, row) => {
    const program = !!row.program_ref, label = program ? m.delete_program : m.delete_reminder;
    return html`<details>
    <summary>${label}</summary>
    <p>${program ? m.program_delete_effect : m.delete_effect}</p>
    <dl class="routine-details">
      <dt>${m.prealert}</dt><dd>${bool(row.prenotification)}</dd>
      <dt>${m.on_fly}</dt><dd>${bool(row.onFly)}</dd>
      <dt>${m.cancelled}</dt><dd>${bool(row.cancel)}</dd>
      <dt>${m.postponed}</dt><dd>${bool(row.postpone)}</dd>
      <dt>${m.postponement_value}</dt><dd>${row.postponeTime ?? m.no_value}</dd>
    </dl>
    <form class="routine-edit" autocomplete="off" @submit=${event => {
      event.preventDefault();
      const form = event.currentTarget, confirm = form.elements.namedItem("confirm").checked;
      form.reset();
      if (program) onAction("delete_program", { reference: row.program_ref, expected: row.program_state,
        roster: current.value.program_roster.state, receipt: current.receipt, confirm });
      else onAction("delete", { reference: row.deletion.reminder_ref, expected: row.deletion.expected, receipt: current.receipt, confirm });
    }}>
      <label><input name="confirm" type="checkbox" required ?disabled=${busy} />${m.confirm_deletion} · ${row.description}</label>
      <my-verisure-button-v1 type="submit" .disabled=${busy} .state=${buttonState({ label, variant: "danger" })}></my-verisure-button-v1>
    </form>
  </details>`;
  };
  const smartGroupForm = (current, group) => html`<details>
    <summary>${m.activate_group} · ${group.type === "DAY" ? m.day_group : m.night_group}</summary>
    ${group.items.map(row => {
      const schedule = row.schedulerInfo ?? row.reminderInfo;
      return schedule ? html`<section class="setting" aria-label=${schedule.description ?? m.unnamed}>
        <h4 class="routine-name">${schedule.description ?? m.unnamed}</h4>
        ${details(schedule, !row.schedulerInfo, true)}
      </section>` : "";
    })}
    <form class="routine-edit" autocomplete="off" @submit=${event => {
      event.preventDefault();
      const form = event.currentTarget, confirm = form.elements.namedItem("confirm").checked;
      form.reset();
      onAction("activate_smart", { reference: group.routine_ref, expected: group.routine_state, receipt: current.receipt, confirm });
    }}>
      <label><input name="confirm" type="checkbox" required ?disabled=${busy} />${m.confirm_group}</label>
      <my-verisure-button-v1 type="submit" .disabled=${busy} .state=${buttonState({ label: m.activate_group, variant: "primary" })}></my-verisure-button-v1>
    </form>
  </details>`;
  const activationForm = (current, row, { action, reference, expected, label, confirmation }) => keyed(
    `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${reference}:${expected}:${action}`,
    html`<form class="routine-edit" autocomplete="off" @submit=${event => {
      event.preventDefault();
      const form = event.currentTarget, confirm = form.elements.namedItem("confirm").checked;
      form.reset();
      onAction(action, { reference, active: !row.active, expected, receipt: current.receipt, confirm });
    }}>
      <label><input name="confirm" type="checkbox" required ?disabled=${busy} />${confirmation}</label>
      <my-verisure-button-v1 type="submit" .disabled=${busy}
        .state=${buttonState({ label, variant: "primary" })}></my-verisure-button-v1>
    </form>`,
  );
  const family = ({ source, observation }) => {
    const current = observation.current, record = current ?? observation.history, data = record?.value;
    return html`<my-verisure-card-v1 id=${source === "protect_me" ? "conectame-reminders" : "routine-" + source}
      .state=${cardState({ title: t(source), headingLevel: 3 })}>
      ${button(m.read + " · " + t(source), () => onAction("read", { source }), busy)}
      ${observation.state !== "confirmed" ? html`<p role="status">${t(observation.state === "unknown" ? "not_read" : observation.state)}</p>` : ""}
      ${record ? receipt(observation) : ""}
      ${data && Object.hasOwn(data, "legal") ? html`<p>${m.consent}: ${data.legal === true ? m.accepted : data.legal === false ? m.review : m.unknown}</p>` : ""}
      ${data && !data.items.length ? html`<p>${m.empty}</p>` : ""}
      ${source === "smart" && current && selected.actions.includes("activate_smart_routine") ? model.smartGroups.filter(group => !group.active).map(group => keyed(
        `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${group.routine_ref}:${group.routine_state}:activate`, smartGroupForm(current, group),
      )) : ""}
      ${current?.value.creation && selected.actions.includes("create_reminder") ? keyed(
        `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:create`, scheduleForm(current),
      ) : ""}
      ${current?.value.program_roster?.actions.length && selected.actions.includes("create_program") ? keyed(
        `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:create-program`, scheduleForm(current, null, true),
      ) : ""}
      ${data?.items.map((row, index) => html`<section class="setting" aria-label=${row.description || row.schedulerInfo?.description || row.reminderInfo?.description || m.unnamed + " " + (index + 1)}>
        <h4 class="routine-name">${row.description || row.schedulerInfo?.description || row.reminderInfo?.description || m.unnamed + " " + (index + 1)}</h4>
        ${source === "smart" ? html`<p>${row.activation ? m.group_status : m.status}: ${status(row.active)}</p>
          ${row.schedulerInfo ? html`<h5>${m.program}</h5>${details(row.schedulerInfo, false)}` : ""}
          ${row.reminderInfo ? html`<h5>${m.reminder}</h5>${details(row.reminderInfo, true)}` : ""}` : details(row, source === "protect_me", !!row.program_ref)}
        ${current && row.program_ref && selected.actions.includes("set_program_active") ? activationForm(current, row, {
          action: "program_activation", reference: row.program_ref, expected: row.program_state,
          label: row.active ? m.deactivate_program : m.activate_program,
          confirmation: row.active ? m.confirm_deactivate_program : m.confirm_activate_program,
        }) : ""}
        ${current && row.program_ref && selected.actions.includes("edit_program") ? keyed(
          `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${row.program_ref}:${row.program_state}:edit-program`,
          scheduleForm(current, row),
        ) : ""}
        ${current?.value.program_roster && row.program_ref && selected.actions.includes("delete_program") ? keyed(
          `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${row.program_ref}:${row.program_state}:delete-program`,
          deletionForm(current, row),
        ) : ""}
        ${current && row.reminder_ref && selected.actions.includes("rename_reminder") ? keyed(
          `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${row.reminder_ref}:${row.reminder_state}`,
          html`<form class="routine-edit" autocomplete="off" @submit=${event => {
            event.preventDefault();
            const form = event.currentTarget, name = form.elements.namedItem("name").value, confirm = form.elements.namedItem("confirm").checked;
            form.reset();
            onAction("rename", { reference: row.reminder_ref, name, expected: row.reminder_state, receipt: current.receipt, confirm });
          }}>
            <label>${m.name}<input name="name" maxlength="256" required autocomplete="off" ?disabled=${busy} /></label>
            <label><input name="confirm" type="checkbox" required ?disabled=${busy} />${m.confirm}</label>
            <my-verisure-button-v1 type="submit" .disabled=${busy} .state=${buttonState({ label: m.save, variant: "primary" })}></my-verisure-button-v1>
          </form>`,
        ) : ""}
        ${current && row.reminder_ref && selected.actions.includes("set_reminder_active") ? activationForm(current, row, {
          action: "activation", reference: row.reminder_ref, expected: row.reminder_state,
          label: row.active ? m.deactivate : m.activate, confirmation: row.active ? m.confirm_deactivate : m.confirm_activate,
        }) : ""}
        ${current && row.reminder_ref && selected.actions.includes("set_reminder_schedule") ? keyed(
          `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${row.reminder_ref}:${row.reminder_state}:schedule`,
          scheduleForm(current, row),
        ) : ""}
        ${current && row.deletion && selected.actions.includes("delete_reminder") ? keyed(
          `${scopeKey}:${selected.entry_id}:${model.instance}:${current.receipt}:${row.deletion.reminder_ref}:${row.deletion.expected}:delete`,
          deletionForm(current, row),
        ) : ""}
      </section>`)}
    </my-verisure-card-v1>`;
  };
  const preference = model.preference, current = preference.current, previous = current ?? preference.history;
  const changed = model.change.current ?? model.change.history;
  const smartChanged = model.smartActivation.current ?? model.smartActivation.history;
  const programDeleted = model.programDeletion.current ?? model.programDeletion.history;
  const survivingProgramReceipt = observation => {
    const record = observation.current ?? observation.history;
    if (record && programDeleted && record.value.program_ref === programDeleted.value.program_ref
        && record.observed_at <= programDeleted.observed_at) return null;
    return record;
  };
  const programChanged = survivingProgramReceipt(model.programActivation);
  const programEdited = survivingProgramReceipt(model.programEdit);
  const programCreated = survivingProgramReceipt(model.programCreation);
  const changeType = !changed ? null : changed.value.deleted === true ? "deletion" : changed.value.created === true ? "creation"
    : Object.hasOwn(changed.value, "time") ? "schedule" : Object.hasOwn(changed.value, "active") ? "activation" : "name";
  const changeLabel = {
    deletion: model.change.current ? m.deleted : m.historical_deletion,
    creation: model.change.current ? m.created : m.historical_creation,
    schedule: model.change.current ? m.schedule_changed : m.historical_schedule,
    activation: model.change.current ? m.activation_changed : m.historical_activation,
    name: model.change.current ? m.changed : m.historical_change,
  };
  return html`<section class="routines" aria-label=${m.title}>
    <h2>${m.title}</h2><p>${m.note}</p>
    <div class="grid">${model.sources.map(family)}</div>
    ${model.sources.some(row => row.source === "legacy") ? html`<section aria-label=${m.preference}>
      <h3>${m.preference}</h3><p>${m.preference_note}</p>
      <p>${previous ? previous.value ? m.failures : m.all : m.unknown}</p>
      ${previous ? receipt(preference) : ""}
      ${current && selected.actions.includes("set_routine_notifications") ? html`<div class="actions">
        ${button(m.failures, () => onAction("notify", { desired: true, expected: current.value, receipt: current.receipt }), busy || current.value === true)}
        ${button(m.all, () => onAction("notify", { desired: false, expected: current.value, receipt: current.receipt }), busy || current.value === false)}
      </div>` : ""}
    </section>` : ""}
    ${changed ? html`<section class="routine-name" role="status">
      <p><strong>${changeLabel[changeType]}</strong>
        · ${changeType === "schedule" ? changed.value.time : changeType === "activation" ? status(changed.value.active) : changed.value.name}${formatTime(changed.observed_at)}</p>
      ${changeType === "schedule" || changeType === "creation" ? html`<dl class="routine-details">
        ${changeType === "creation" ? html`<dt>${m.status}</dt><dd>${status(changed.value.active)}</dd>
          <dt>${m.action}</dt><dd>${m["condition_" + changed.value.condition]}</dd>
          <dt>${m.time}</dt><dd>${changed.value.time}</dd>` : ""}
        <dt>${m.from}</dt><dd>${changed.value.start_date}</dd>
        <dt>${m.until}</dt><dd>${changed.value.end_date ?? m.indefinite}</dd>
        <dt>${m.days}</dt><dd>${weekdays(changed.value.days).map(index => m.weekday[index]).join(", ")}</dd>
      </dl>` : ""}
    </section>` : ""}
    ${smartChanged ? html`<p class="routine-name" role="status"><strong>${model.smartActivation.current ? m.group_activated : m.historical_group_activation}</strong>
      · ${m.enabled}${formatTime(smartChanged.observed_at)}</p>` : ""}
    ${programChanged ? html`<p class="routine-name" role="status"><strong>${model.programActivation.current ? m.program_activation_verified : m.historical_program_activation}</strong>
      · ${status(programChanged.value.active)}${formatTime(programChanged.observed_at)}</p>` : ""}
    ${programEdited ? html`<div class="routine-name" role="status">
      <p><strong>${model.programEdit.current ? m.program_edit_verified : m.historical_program_edit}</strong>
        · ${programEdited.value.name}${formatTime(programEdited.observed_at)}</p>
      <dl class="routine-details">
        <dt>${m.time}</dt><dd>${programEdited.value.time}</dd>
        <dt>${m.days}</dt><dd>${weekdays(programEdited.value.days).map(day => m.weekday[day]).join(", ")}</dd>
        <dt>${m.from}</dt><dd>${programEdited.value.start_date}</dd>
        <dt>${m.until}</dt><dd>${programEdited.value.end_date ?? m.indefinite}</dd>
      </dl>
    </div>` : ""}
    ${programCreated ? html`<p class="routine-name" role="status">
      <strong>${model.programCreation.current ? m.program_created : m.historical_program_creation}</strong>
      · ${programCreated.value.name} · ${m[actions[programCreated.value.mode]]} · ${status(programCreated.value.active)}${formatTime(programCreated.observed_at)}
    </p>` : ""}
    ${programDeleted ? html`<p class="routine-name" role="status">
      <strong>${model.programDeletion.current ? m.program_deleted : m.historical_program_deletion}</strong>
      · ${programDeleted.value.name}${formatTime(programDeleted.observed_at)}
    </p>` : ""}
  </section>`;
}
