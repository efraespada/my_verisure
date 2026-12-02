import { LitElement, html, css } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { HaCard } from "@vypdev/ha-ui/card";
import { HaButton } from "@vypdev/ha-ui/button";
import { cardState } from "@vypdev/ha-ui/card-contracts";
import { buttonState } from "@vypdev/ha-ui/button-contracts";
import { PanelController } from "./controller.js";

// Classes are registered only under this integration's names, never ha-ui's globals.
if (!customElements.get("my-verisure-card-v1"))
  customElements.define("my-verisure-card-v1", class extends HaCard {});
if (!customElements.get("my-verisure-button-v1"))
  customElements.define("my-verisure-button-v1", class extends HaButton {});

const messages = {
  en: {
    installation: "Installation",
    choose: "Choose an installation",
    refresh: "Refresh view",
    devices: "Devices",
    empty: "No physical devices are available.",
    alias: "Name in Verisure",
    save: "Save name",
    read: "Read participation",
    day: "Day mode",
    night: "Night mode",
    chime: "Contact chime",
    on: "Enable",
    off: "Disable",
    yes: "Enabled",
    no: "Disabled",
    unknown: "Not observed",
    pending: "Waiting for Verisure confirmation",
    confirmed: "Saved and verified",
    read_confirmed: "Settings read and verified",
    intervention_required:
      "Verification required. Continue through Reconfigure.",
    unconfirmed:
      "The result could not be confirmed. Check the current setting before retrying.",
    catalog_unavailable:
      "The installation view is unavailable. Refresh to try again.",
    control_unavailable: "This control is unavailable.",
    management_disabled:
      "Installation management is disabled. Enable it in the integration options.",
    stale: "The installation snapshot is stale. Wait for the next update.",
    capabilities_unavailable: "Current permissions are unavailable.",
    inventory_unavailable: "The inventory could not be resolved safely.",
    restricted: "No supported changes are permitted for this device.",
    settings: "Integration and protected settings",
    note: "Device names change in Verisure. Local Home Assistant names and areas are preserved.",
    history: "Last confirmed",
    source: "Source",
    observed: "Observed",
    state: "State",
    device_program: "Device program",
    panel_confirmation: "Panel command confirmation",
    inventory: "Inventory",
    unknown_state: "Unknown",
    stale_state: "Expired",
    unconfirmed_state: "Unconfirmed",
    pending_state: "Pending",
    confirmed_state: "Confirmed",
    title: "Device settings",
    menu: "Open sidebar",
    error: "Action unavailable",
  },
  es: {
    installation: "Instalación",
    choose: "Elige una instalación",
    refresh: "Actualizar vista",
    devices: "Dispositivos",
    empty: "No hay dispositivos físicos disponibles.",
    alias: "Nombre en Verisure",
    save: "Guardar nombre",
    read: "Leer participación",
    day: "Modo día",
    night: "Modo noche",
    chime: "Timbre del contacto",
    on: "Activar",
    off: "Desactivar",
    yes: "Activado",
    no: "Desactivado",
    unknown: "Sin consultar",
    pending: "Esperando la confirmación de Verisure",
    confirmed: "Guardado y verificado",
    read_confirmed: "Ajustes leídos y verificados",
    intervention_required:
      "Se requiere verificación. Continúa desde Reconfigurar.",
    unconfirmed:
      "No se pudo confirmar el resultado. Consulta el ajuste actual antes de reintentar.",
    catalog_unavailable:
      "La vista de la instalación no está disponible. Actualiza para reintentar.",
    control_unavailable: "Este control no está disponible.",
    management_disabled:
      "Gestión de la instalación está desactivada. Actívala en las opciones de la integración.",
    stale:
      "La información de la instalación está caducada. Espera la próxima actualización.",
    capabilities_unavailable: "Los permisos actuales no están disponibles.",
    inventory_unavailable:
      "No se pudo identificar el inventario de forma segura.",
    restricted: "Este dispositivo no permite cambios compatibles.",
    settings: "Integración y ajustes protegidos",
    note: "El nombre cambia en Verisure. Se conservan los nombres y las áreas locales de Home Assistant.",
    history: "Última confirmación",
    source: "Origen",
    observed: "Observación",
    state: "Estado",
    device_program: "Programa del dispositivo",
    panel_confirmation: "Confirmación del panel",
    inventory: "Inventario",
    unknown_state: "Desconocido",
    stale_state: "Caducado",
    unconfirmed_state: "Sin confirmar",
    pending_state: "Pendiente",
    confirmed_state: "Confirmado",
    title: "Ajustes de dispositivos",
    menu: "Abrir barra lateral",
    error: "Acción no disponible",
  },
};

class MyVerisurePanel extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    panel: { attribute: false },
    _revision: { state: true },
  };
  static styles = css`
    :host {
      display: block;
      color: var(--primary-text-color, #202124);
      background: var(--primary-background-color, #f5f5f5);
      min-height: 100%;
      font-family: var(
        --paper-font-body1_-_font-family,
        Roboto,
        Arial,
        sans-serif
      );
    }
    * {
      box-sizing: border-box;
    }
    header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 20px;
      background: var(
        --app-header-background-color,
        var(--primary-color, #03a9f4)
      );
      color: var(--app-header-text-color, #fff);
    }
    h1 {
      font-size: 20px;
      margin: 0;
    }
    header button {
      background: transparent;
      color: inherit;
      border: 0;
      font-size: 24px;
      min-width: 44px;
      min-height: 44px;
    }
    main {
      max-width: 1280px;
      margin: auto;
      padding: 24px;
    }
    h2 {
      font-size: 24px;
    }
    p {
      line-height: 1.55;
    }
    .toolbar {
      display: flex;
      align-items: end;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 24px;
    }
    .toolbar label {
      flex: 1;
      min-width: 180px;
      max-width: 480px;
    }
    label {
      display: block;
      font-weight: 500;
    }
    input,
    select {
      display: block;
      width: 100%;
      min-height: 44px;
      margin-top: 8px;
      padding: 10px;
      border: 1px solid var(--divider-color, #aaa);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: inherit;
      font: inherit;
    }
    input:focus-visible,
    select:focus-visible,
    button:focus-visible,
    a:focus-visible {
      outline: 3px solid var(--primary-color, #03a9f4);
      outline-offset: 3px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
      gap: 20px;
    }
    my-verisure-card-v1 {
      min-width: 0;
    }
    form {
      display: flex;
      flex-direction: column;
      align-items: start;
      gap: 12px;
      margin-bottom: 16px;
    }
    .setting {
      padding: 16px 0;
      border-top: 1px solid var(--divider-color, #ddd);
    }
    .setting h3 {
      margin: 0 0 8px;
      font-size: 16px;
    }
    .actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }
    .status {
      border-inline-start: 4px solid var(--primary-color, #03a9f4);
      padding: 12px;
      margin: 16px 0;
    }
    .error {
      border-color: var(--error-color, #db4437);
    }
    small {
      display: block;
      line-height: 1.6;
      color: var(--secondary-text-color, #666);
      overflow-wrap: anywhere;
    }
    a {
      color: var(--primary-color, #0288d1);
      line-height: 1.8;
    }
    .meta {
      margin: 0 0 12px;
      color: var(--secondary-text-color, #666);
    }
    @media (max-width: 600px) {
      main {
        padding: 16px;
      }
      .toolbar {
        align-items: stretch;
      }
      .toolbar label {
        max-width: none;
      }
      .toolbar my-verisure-button-v1 {
        align-self: start;
      }
    }
  `;
  constructor() {
    super();
    this._revision = 0;
    this._controller = null;
    this._timer = null;
    this._visibility = () => {
      if (!document.hidden) this._refresh();
    };
  }
  connectedCallback() {
    super.connectedCallback();
    document.addEventListener("visibilitychange", this._visibility);
    this._connect();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    document.removeEventListener("visibilitychange", this._visibility);
    clearInterval(this._timer);
    this._timer = null;
    this._controller?.dispose();
    this._controller = null;
  }
  updated(changes) {
    if (changes.has("hass")) this._connect();
  }
  _connect() {
    if (!this.isConnected || !this.hass || this._controller) return;
    this._controller = new PanelController(
      (msg) => this.hass.callWS(msg),
      () => {
        this._revision++;
      },
    );
    this._controller.refresh();
    this._timer = setInterval(() => {
      if (!document.hidden) this._refresh();
    }, 15000);
  }
  _refresh() {
    if (
      this._controller &&
      !this._controller.state.busy &&
      !this._controller.state.loading
    )
      this._controller.refresh();
  }
  _t(key) {
    return (
      messages[this.hass?.language?.startsWith("es") ? "es" : "en"][key] ?? key
    );
  }
  _button(label, action, disabled = false) {
    return html`<my-verisure-button-v1
      .disabled=${disabled}
      .state=${buttonState({ label, variant: "outlined" })}
      @ha-press-request=${action}
    ></my-verisure-button-v1>`;
  }
  _observation(row, field) {
    const item = row.settings?.[field];
    const value = item?.value;
    const current =
      typeof value === "boolean"
        ? this._t(value ? "yes" : "no")
        : typeof value === "string"
          ? value
          : this._t("unknown");
    return html`<span>${current}</span>${item
        ? html`<small
              >${this._t("state")}:
              ${this._t(item.state + "_state")}${item.source
                ? html` · ${this._t("source")}: ${this._t(item.source)}`
                : ""}${this._time(item.observed_at)}</small
            >${item.last_confirmed && item.state !== "confirmed"
              ? html`<small
                  >${this._t("history")}:
                  ${typeof item.last_confirmed.value === "boolean"
                    ? this._t(item.last_confirmed.value ? "yes" : "no")
                    : (item.last_confirmed.value ??
                      this._t("unknown"))}${this._time(
                    item.last_confirmed.observed_at,
                  )}</small
                >`
              : ""}`
        : ""}`;
  }
  _time(epoch) {
    return typeof epoch === "number"
      ? html` · ${new Date(epoch * 1000).toLocaleString(this.hass?.language)}`
      : "";
  }
  _setting(row, field, label, action, key, busy) {
    return html`<section class="setting" aria-label=${label}>
      <h3>${label}</h3>
      ${this._observation(row, field)}
      ${row.actions.includes(action)
        ? html`<div class="actions">
            ${[true, false].map((value) =>
              this._button(
                this._t(value ? "on" : "off") + " · " + label,
                () => this._controller.execute(row.reference, action, { [key]: value }),
                busy,
              ),
            )}
          </div>`
        : ""}
    </section>`;
  }
  _device(row, busy) {
    return html`<my-verisure-card-v1
      .state=${cardState({ title: row.alias || row.family, headingLevel: 3 })}
    >
      <p class="meta">${row.family}</p>
      ${row.actions.includes("rename_device")
        ? html`<form
              @submit=${(event) => {
                event.preventDefault();
                const input = event.currentTarget.elements.namedItem("alias");
                this._controller.execute(row.reference, "rename_device", {
                  alias: input.value,
                });
              }}
            >
              <label
                >${this._t("alias")}<input
                  name="alias"
                  aria-label=${this._t("alias") +
                  " · " +
                  (row.alias || row.family)}
                  .defaultValue=${row.alias ?? ""}
                  maxlength="11"
                  pattern="[a-zA-Z0-9 ]{1,11}"
                  required
                  ?disabled=${busy}
              /></label>
              <my-verisure-button-v1
                type="submit"
                .disabled=${busy}
                .state=${buttonState({
                  label: this._t("save"),
                  variant: "primary",
                })}
              ></my-verisure-button-v1>
            </form>
            ${row.settings?.alias ? this._observation(row, "alias") : ""}`
        : ""}
      ${row.actions.includes("get_sensor_modes")
        ? html`<div class="actions">
            ${this._button(
              this._t("read"),
              () =>
                this._controller.execute(row.reference, "get_sensor_modes", {}),
              busy,
            )}
          </div>`
        : ""}
      ${row.actions.includes("get_sensor_modes") ||
      row.actions.includes("set_sensor_modes")
        ? html`${this._setting(
            row,
            "partial_day",
            this._t("day"),
            "set_sensor_modes",
            "partial_day",
            busy,
          )}${this._setting(
            row,
            "partial_night",
            this._t("night"),
            "set_sensor_modes",
            "partial_night",
            busy,
          )}`
        : ""}
      ${row.actions.includes("set_device_chime")
        ? this._setting(
            row,
            "chime",
            this._t("chime"),
            "set_device_chime",
            "enabled",
            busy,
          )
        : ""}
      ${!row.actions.length ? html`<p>${this._t("restricted")}</p>` : ""}
    </my-verisure-card-v1>`;
  }
  render() {
    const state = this._controller?.state ?? {
      entries: [],
      selected: null,
      loading: true,
      busy: false,
      error: "",
      notice: "",
    };
    const busy = state.busy || state.loading;
    return html`<header>
        ${this.narrow
          ? html`<button
              aria-label=${this._t("menu")}
              @click=${() =>
                this.dispatchEvent(
                  new CustomEvent("hass-toggle-menu", {
                    bubbles: true,
                    composed: true,
                  }),
                )}
            >
              ☰
            </button>`
          : ""}
        <h1>My Verisure</h1>
      </header>
      <main>
        <h2>${this._t("title")}</h2>
        <p>${this._t("note")}</p>
        <div class="toolbar">
          <label
            >${this._t("installation")}<select
              aria-label=${this._t("installation")}
              .value=${this._controller?.selection ?? ""}
              ?disabled=${state.busy}
              @change=${(event) => this._controller.select(event.target.value)}
            >
              <option value="">${this._t("choose")}</option>
              ${state.entries.map(
                (entry) =>
                  html`<option
                    value=${entry.entry_id}
                    ?disabled=${!entry.ready}
                  >
                    ${entry.title}
                  </option>`,
              )}
            </select></label
          >${this._button(this._t("refresh"), () => this._refresh(), busy)}
        </div>
        <a href="/config/integrations/integration/my_verisure"
          >${this._t("settings")}</a
        >
        ${state.error
          ? html`<p class="status error" role="alert">
              ${this._t(state.error)}
            </p>`
          : ""}
        ${state.notice
          ? html`<p class="status" role="status">${this._t(state.notice)}</p>`
          : ""}
        ${state.selected?.reason
          ? html`<p class="status" role="status">
              ${this._t(state.selected.reason)}
            </p>`
          : ""}
        ${state.selected
          ? html`<h2>${this._t("devices")}</h2>
              ${!state.selected.devices.length
                ? html`<p>${this._t("empty")}</p>`
                : ""}
              <div class="grid">
                ${repeat(
                  state.selected.devices,
                  (row) => state.selected.entry_id + row.reference,
                  (row) => this._device(row, busy),
                )}
              </div>`
          : ""}
      </main>`;
  }
}
if (!customElements.get("my-verisure-panel"))
  customElements.define("my-verisure-panel", MyVerisurePanel);
