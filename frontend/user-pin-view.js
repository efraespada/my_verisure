import { html } from "lit";
import { keyed } from "lit/directives/keyed.js";
import { buttonState } from "@vypdev/ha-ui/button-contracts";

const text = {
  en: {
    title: "Private users and PIN", read: "Read users and PIN presence", change: "Change one PIN", choose: "Choose", user: "User", continue: "Continue", close: "Hide and close", cancel: "Cancel", send: "Send SMS", verify: "Verify", pending: "Waiting for Verisure…",
    alias: "Alias", role: "Role", has_pin: "PIN configured", app_access: "App access", assignments: "Assigned access devices", unknown: "Unavailable", empty: "Empty", yes: "Yes", no: "No",
    note: "The saved PIN value cannot be read. Each query or change may require a separate SMS.", rule: "Enter four eligible digits. The PIN and its derived duress code will be reviewed together.", value: "New PIN", repeat: "Repeat new PIN", duress: "Derived duress code", confirm: "Apply this PIN and its derived duress code",
    confirmation: "Completion confirms the operation and checks PIN presence and preserved user details. The saved PIN value cannot be compared.", code: "Private SMS code",
    user_pin_sms_sent: "Verisure acknowledged SMS delivery for this step.", user_pin_previous_sms: "Use the previously acknowledged SMS for the PIN change.",
    user_pin_operation_confirmed: "Verisure confirmed the operation. A new read confirmed PIN presence and preserved user details. The saved PIN value is not readable.", user_pin_empty: "Verisure returned an empty user list.",
    user_pin_input_invalid: "Check the fields for this private step.", user_pin_expired: "This private form is no longer current. Open a new one.", user_pin_unavailable: "Private user and PIN management is unavailable.", user_pin_changes_unavailable: "PIN changes are currently unavailable. You can read users and PIN presence.", management_disabled: "Enable Installation management in the options.",
    user_pin_unconfirmed: "The result could not be confirmed. Read the current user before repeating.", user_pin_conflict: "The user changed during this operation. Read the current details before another change.",
    user_pin_operation_unconfirmed: "Verisure accepted the change, but completion was not confirmed. Read the current result without repeating the change.", user_pin_readback_unconfirmed: "Verisure completed the operation, but its user readback was not confirmed. Read the current result without repeating the change.",
    user_pin_paused: "Verisure paused requests. Wait before another query.", user_pin_paused_after_write: "Verisure accepted the change and paused verification. Wait and read the result without repeating the change.",
    read_phone: "Choose a phone to read the users.", preflight_phone: "Choose a phone to check the user before changing it.", write_phone: "Choose a phone for the selected PIN change.", status_phone: "Choose a phone to check completion of the PIN operation.", readback_phone: "Choose a phone to check PIN presence and preserved details.",
    read_verify: "Confirm the user query.", preflight_verify: "Confirm the fresh preflight query.", write_verify: "Confirm the selected PIN change.", status_verify: "Confirm the operation-status query.", readback_verify: "Confirm the independent preservation query.", write_resume: "The preflight is verified. Re-enter the earlier change SMS, which differs from the read code. The entered code was discarded.",
  },
  es: {
    title: "Usuarios y PIN privados", read: "Consultar usuarios y presencia de PIN", change: "Cambiar un PIN", choose: "Elige una opción", user: "Usuario", continue: "Continuar", close: "Ocultar y cerrar", cancel: "Cancelar", send: "Enviar SMS", verify: "Verificar", pending: "Esperando a Verisure…",
    alias: "Alias", role: "Rol", has_pin: "PIN configurado", app_access: "Acceso a la app", assignments: "Dispositivos de acceso asignados", unknown: "No disponible", empty: "Vacío", yes: "Sí", no: "No",
    note: "No se puede consultar el valor del PIN guardado. Cada consulta o cambio puede pedir un SMS distinto.", rule: "Introduce cuatro dígitos admitidos. Se revisarán juntos el PIN y su código de coacción derivado.", value: "PIN nuevo", repeat: "Repite el PIN nuevo", duress: "Código de coacción derivado", confirm: "Aplicar este PIN y su código de coacción derivado",
    confirmation: "La finalización confirma la operación y comprueba la presencia de PIN y los datos conservados. No se puede comparar el valor del PIN guardado.", code: "Código privado del SMS",
    user_pin_sms_sent: "Verisure confirmó el envío del SMS de este paso.", user_pin_previous_sms: "Usa el SMS del cambio de PIN cuyo envío ya se confirmó.",
    user_pin_operation_confirmed: "Verisure confirmó la operación. Una lectura nueva confirmó la presencia de PIN y los datos conservados. No se puede leer el valor del PIN guardado.", user_pin_empty: "Verisure devolvió una lista de usuarios vacía.",
    user_pin_input_invalid: "Revisa los campos de este paso privado.", user_pin_expired: "Este formulario privado ya no está vigente. Abre uno nuevo.", user_pin_unavailable: "La gestión privada de usuarios y PIN no está disponible.", user_pin_changes_unavailable: "Los cambios de PIN no están disponibles actualmente. Puedes consultar los usuarios y la presencia de PIN.", management_disabled: "Activa Gestión de la instalación en las opciones.",
    user_pin_unconfirmed: "No se pudo confirmar el resultado. Consulta el usuario actual antes de repetir.", user_pin_conflict: "El usuario cambió durante esta operación. Consulta sus datos actuales antes de otro cambio.",
    user_pin_operation_unconfirmed: "Verisure aceptó el cambio, pero su finalización no quedó confirmada. Consulta el resultado actual sin repetir el cambio.", user_pin_readback_unconfirmed: "Verisure completó la operación, pero la lectura posterior del usuario no quedó confirmada. Consulta el resultado actual sin repetir el cambio.",
    user_pin_paused: "Verisure ha pausado las peticiones. Espera antes de otra consulta.", user_pin_paused_after_write: "Verisure aceptó el cambio y pausó la comprobación. Espera y consulta el resultado sin repetir el cambio.",
    read_phone: "Elige un teléfono para consultar los usuarios.", preflight_phone: "Elige un teléfono para comprobar el usuario antes del cambio.", write_phone: "Elige un teléfono para el cambio de PIN seleccionado.", status_phone: "Elige un teléfono para comprobar la finalización de la operación de PIN.", readback_phone: "Elige un teléfono para comprobar la presencia de PIN y los datos conservados.",
    read_verify: "Confirma la consulta de usuarios.", preflight_verify: "Confirma la nueva lectura previa.", write_verify: "Confirma el cambio de PIN seleccionado.", status_verify: "Confirma la consulta del estado de la operación.", readback_verify: "Confirma la consulta independiente de los datos conservados.", write_resume: "La lectura previa ya está verificada. Vuelve a introducir el SMS anterior del cambio, distinto del código de lectura. El código introducido se descartó.",
  },
};

export function userPinView({ selected, state, generation, busy, language, button, onStart, onSubmit, onCancel }) {
  const t = key => text[language?.startsWith("es") ? "es" : "en"][key];
  const available = selected?.reason === null && Array.isArray(selected.private_actions);
  const step = state?.step, expected = { entry: state?.entryId, generation, receipt: state?.receipt, step };
  const display = value => value === null ? t("unknown") : value === "" ? t("empty") : typeof value === "boolean" ? t(value ? "yes" : "no") : value;
  return html`${available && selected.private_actions.includes("user_pin_read") ? html`<section class="pin-controls"><h2>${t("title")}</h2><div class="actions">
    ${button(t("read"), () => onStart("read", selected.entry_id), busy)}
    ${selected.private_actions.includes("user_pin_change") ? button(t("change"), () => onStart("change", selected.entry_id), busy) : ""}
  </div></section>` : ""}
  ${state?.error ? html`<p class="status error" role="alert">${t(state.error)}</p>` : ""}
  ${state?.notice ? html`<p class="status" role="status">${t(state.notice)}</p>` : ""}
  ${state?.entryId ? html`<section class="private private-pin" aria-label=${t("title")}><h2>${t(state.mode === "read" ? "read" : "change")}</h2><p>${t("note")}</p>
    ${step === "user_pin_view" ? html`<dl>${["alias", "role", "has_pin", "app_access", "assignments"].map(key => html`<dt>${t(key)}</dt><dd>${display(state.details[key])}</dd>`)}</dl>` : step ? keyed(state.receipt, html`<form autocomplete="off" @submit=${event => {
      event.preventDefault(); const form = event.currentTarget; if (!form.reportValidity()) return;
      const values = Object.fromEntries(new FormData(form)); if (step === "user_pin_review") values.pin_confirm = values.pin_confirm === "on";
      form.reset(); onSubmit(values, expected);
    }}>
      ${step === "user_pin_select" ? html`<label>${t("user")}<select name="user_ref" required ?disabled=${state.busy}><option value="">${t("choose")}</option>${state.options.map(([value, label]) => html`<option value=${value}>${label}</option>`)}</select></label>`
        : step === "user_pin_edit" ? html`<p>${t("rule")}</p>${["pin_value", "pin_repeat"].map((name, index) => html`<label>${t(index ? "repeat" : "value")}<input name=${name} type="password" inputmode="numeric" autocomplete="new-password" pattern="[0-9]{4}" minlength="4" maxlength="4" required ?disabled=${state.busy}/></label>`)}`
        : step === "user_pin_review" ? html`<dl><dt>${t("user")}</dt><dd>${display(state.review.alias)}</dd><dt>${t("duress")}</dt><dd>${state.review.duress}</dd></dl><p>${t("confirmation")}</p><label><input name="pin_confirm" type="checkbox" required ?disabled=${state.busy}/>${t("confirm")}</label>`
        : step.endsWith("_phone") ? html`<p>${t(step.replace("user_pin_", ""))}</p><label>${t("choose")}<select name="phone_id" required ?disabled=${state.busy}><option value="">${t("choose")}</option>${state.options.map(([value, label]) => html`<option value=${value}>${label}</option>`)}</select></label>`
        : html`<p>${t(step.replace("user_pin_", ""))}</p><label>${t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="off" pattern="[0-9]{6,8}" minlength="6" maxlength="8" required ?disabled=${state.busy}/></label>`}
      <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({ label: t(step.endsWith("_phone") ? "send" : step.endsWith("_verify") || step.endsWith("_resume") ? "verify" : "continue"), variant: "primary" })}></my-verisure-button-v1>
    </form>`) : html`<p role="status">${t("pending")}</p>`}
    ${button(t(step === "user_pin_view" ? "close" : "cancel"), onCancel)}
  </section>` : ""}`;
}
