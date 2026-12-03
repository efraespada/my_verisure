import { html } from "lit";
import { keyed } from "lit/directives/keyed.js";
import { buttonState } from "@vypdev/ha-ui/button-contracts";

const text = {
  en: {
    title: "Private codewords", read: "Read codewords", change: "Change one codeword", close: "Hide and close", cancel: "Cancel", choose: "Choose", continue: "Continue", send: "Send SMS", verify: "Verify", pending: "Waiting for Verisure…",
    note: "Only this private form receives the words and codes. It expires after five minutes. Verisure may request separate SMS for each read or change.",
    kind: "Word to change", value: "New word", repeat: "Repeat new word", confirm: "Apply the change to the selected word", rule: "Use 2–20 ASCII letters. Only the selected word will change.",
    securitas: "Verisure word", customer: "Your word", coercion: "Duress word", unknown: "Unavailable", empty: "Reported empty",
    read_phone: "Choose a phone to read the words.", read_verify: "Enter the SMS code for the private read.",
    preflight_phone: "Choose a phone to check the current words before changing them.", preflight_verify: "Enter the SMS code for the preflight read.",
    write_phone: "Choose a phone to authorize the selected change.", write_verify: "Enter the SMS code for the selected change.",
    readback_phone: "Verisure accepted the change. Choose a phone to verify its saved result; the write will not be repeated.", readback_verify: "Enter the SMS code for readback verification. The write will not be repeated.",
    write_resume: "The preflight read is verified. Re-enter the earlier SMS code for the change, not the read code. The previously entered code was discarded.",
    code: "Private SMS code", codewords_verified: "Verisure verified the requested word and preserved the others through a new read.",
    codewords_sms_sent: "Verisure acknowledged SMS delivery for this step.", codewords_previous_sms: "Use the previously acknowledged SMS for the change.",
    codewords_input_invalid: "Check the fields for this private step.", codewords_unconfirmed: "The result could not be confirmed. Read the current words before repeating.",
    codewords_expired: "This private form is no longer current. Open a new one.", codewords_unavailable: "Private codeword management is unavailable.", management_disabled: "Enable Installation management in the options.",
    codewords_conflict: "The words changed during this operation. Read them again before another change.",
    codewords_readback_unconfirmed: "Verisure accepted the change, but its readback was not confirmed. Read the current result; do not repeat the write.",
    codewords_paused: "Verisure paused requests. Wait before another query.", codewords_paused_after_write: "Verisure accepted the change and paused verification. Wait and read the result without repeating the write.",
  },
  es: {
    title: "Palabras clave privadas", read: "Consultar palabras clave", change: "Cambiar una palabra", close: "Ocultar y cerrar", cancel: "Cancelar", choose: "Elegir", continue: "Continuar", send: "Enviar SMS", verify: "Verificar", pending: "Esperando a Verisure…",
    note: "Solo este formulario privado recibe las palabras y los códigos. Caduca a los cinco minutos. Verisure puede solicitar un SMS distinto para cada consulta o cambio.",
    kind: "Palabra que quieres cambiar", value: "Nueva palabra", repeat: "Repetir nueva palabra", confirm: "Aplicar el cambio a la palabra elegida", rule: "Usa de 2 a 20 letras sin acentos. Solo cambiará la palabra elegida.",
    securitas: "Palabra de Verisure", customer: "Tu palabra", coercion: "Palabra de coacción", unknown: "No disponible", empty: "Valor vacío comunicado",
    read_phone: "Elige un teléfono para consultar las palabras.", read_verify: "Introduce el código del SMS de la consulta privada.",
    preflight_phone: "Elige un teléfono para comprobar el estado actual antes del cambio.", preflight_verify: "Introduce el código del SMS de la comprobación previa.",
    write_phone: "Elige un teléfono para autorizar el cambio elegido.", write_verify: "Introduce el código del SMS del cambio elegido.",
    readback_phone: "Verisure aceptó el cambio. Elige un teléfono para verificar el resultado guardado; no se repetirá la escritura.", readback_verify: "Introduce el código del SMS de la comprobación posterior. No se repetirá la escritura.",
    write_resume: "La lectura previa ya se verificó. Introduce de nuevo el código del SMS del cambio, no el de la consulta. El código introducido antes se descartó.",
    code: "Código privado del SMS", codewords_verified: "Verisure verificó la palabra solicitada y conservó las otras mediante una lectura nueva.",
    codewords_sms_sent: "Verisure confirmó el envío del SMS de este paso.", codewords_previous_sms: "Usa el SMS del cambio cuyo envío ya se confirmó.",
    codewords_input_invalid: "Revisa los campos de este paso privado.", codewords_unconfirmed: "No se pudo confirmar el resultado. Consulta las palabras actuales antes de repetir.",
    codewords_expired: "El formulario privado ya no está vigente. Abre uno nuevo.", codewords_unavailable: "La gestión privada de palabras clave no está disponible.", management_disabled: "Activa Gestión de la instalación en las opciones.",
    codewords_conflict: "Las palabras cambiaron durante la operación. Consúltalas antes de intentar otro cambio.",
    codewords_readback_unconfirmed: "Verisure aceptó el cambio, pero su lectura posterior no quedó confirmada. Consulta el resultado actual; no repitas la escritura.",
    codewords_paused: "Verisure ha pausado las peticiones. Espera antes de otra consulta.", codewords_paused_after_write: "Verisure aceptó el cambio y pausó la comprobación. Espera y consulta el resultado sin repetir la escritura.",
  },
};

export function codewordsView({ selected, state, generation, busy, language, button, onStart, onSubmit, onCancel }) {
  const t = key => text[language?.startsWith("es") ? "es" : "en"][key];
  const can = selected?.reason === null && Array.isArray(selected.private_actions) && selected.private_actions.includes("codewords");
  const step = state?.step;
  const expected = { entry: state?.entryId, generation, receipt: state?.receipt, step };
  const phase = step?.replace(/^codewords_/, "");
  return html`${can ? html`<section class="word-controls"><h2>${t("title")}</h2><div class="actions">
    ${button(t("read"), () => onStart("read", selected.entry_id), busy)}${button(t("change"), () => onStart("change", selected.entry_id), busy)}
  </div></section>` : ""}
  ${state?.error ? html`<p class="status error" role="alert">${t(state.error)}</p>` : ""}
  ${state?.notice ? html`<p class="status" role="status">${t(state.notice)}</p>` : ""}
  ${state?.entryId ? html`<section class="private private-codewords" aria-label=${t("title")}>
    <h2>${t(state.mode === "read" ? "read" : "change")}</h2><p>${t("note")}</p>
    ${step === "codewords_view" ? html`<dl class="private-words">${["securitas", "customer", "coercion"].map(kind => html`<dt>${t(kind)}</dt><dd>${state.words[kind] === null ? t("unknown") : state.words[kind] === "" ? t("empty") : state.words[kind]}</dd>`)}</dl>` : step ? keyed(state.receipt, html`<form autocomplete="off" @submit=${event => {
      event.preventDefault(); const form = event.currentTarget;
      if (!form.reportValidity()) return;
      const values = Object.fromEntries(new FormData(form));
      if (step === "codewords_change") values.word_confirm = values.word_confirm === "on";
      form.reset(); onSubmit(values, expected);
    }}>
      ${step === "codewords_change" ? html`<p>${t("rule")}</p>
        <label>${t("kind")}<select name="word_kind" required ?disabled=${state.busy}><option value="">${t("choose")}</option>${["securitas", "customer", "coercion"].map(kind => html`<option value=${kind}>${t(kind)}</option>`)}</select></label>
        <label>${t("value")}<input name="word_value" type="password" autocomplete="new-password" pattern="[A-Za-z]{2,20}" minlength="2" maxlength="20" required ?disabled=${state.busy}/></label>
        <label>${t("repeat")}<input name="word_repeat" type="password" autocomplete="new-password" pattern="[A-Za-z]{2,20}" minlength="2" maxlength="20" required ?disabled=${state.busy}/></label>
        <label><input name="word_confirm" type="checkbox" required ?disabled=${state.busy}/>${t("confirm")}</label>
      ` : step.endsWith("_phone") ? html`<p>${t(phase)}</p><label>${t("choose")}<select name="phone_id" required ?disabled=${state.busy}><option value="">${t("choose")}</option>${state.options.map(([value, label]) => html`<option value=${value}>${label}</option>`)}</select></label>`
        : html`<p>${t(phase)}</p><label>${t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="off" pattern="[0-9]{6,8}" minlength="6" maxlength="8" required ?disabled=${state.busy}/></label>`}
      <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({ label: t(step === "codewords_change" ? "continue" : step.endsWith("_phone") ? "send" : "verify"), variant: "primary" })}></my-verisure-button-v1>
    </form>`) : html`<p role="status">${t("pending")}</p>`}
    ${button(t(step === "codewords_view" ? "close" : "cancel"), onCancel)}
  </section>` : ""}`;
}
