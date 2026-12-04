// Presentation state only. HA services and core policies remain authoritative.
import { comfortScope, scopedComfort } from "./comfort.js";
import { panelDelays, delayAllowed, delayChange, delayConfirmed } from "./delays.js";
import { entryRoute } from "./entry-route.js";
import { routineModel, routineIntent, routineConfirmed } from "./routines.js";
import { historyModel, historyIntent, historyConfirmed } from "./history.js";
import { contactReadConfirmed, contactsAllowed } from "./contact-states.js";
import { REMOTE_REVISION_ACTION, fetchRemoteRevisionReport, remoteRevisionAllowed, remoteRevisionConfirmed, remoteRevisionReport } from "./remote-revision.js";

export class PanelController {
  constructor(send, changed, now = () => performance.now(), wall = () => Date.now() / 1000, fetchAuth) {
    this.send = send;
    this.changed = changed;
    this.now = now;
    this.wall = wall;
    this.fetchAuth = fetchAuth;
    this.clearComfort();
    this.active = true;
    this.selection = null;
    this._queuedRoute = null;
    this.generation = 0;
    this.state = {
      entries: [],
      selected: null,
      loading: false,
      busy: false,
      error: "",
      notice: "",
    };
  }
  dispose() {
    this.active = false;
    this.generation++;
    this.state.selected = null;
    this._queuedRoute = null;
    this.clearComfort();
  }
  async select(id) {
    if (!this.active || this.state.busy) return;
    this.selection = id || null;
    this.clearComfort();
    this.state.selected = null;
    this.state.error = "";
    this.state.notice = "";
    await this.refresh();
  }
  async setRoute(search, blocked = false) {
    if (!this.active) return;
    const requested = entryRoute(search);
    this._queuedRoute = requested.requested ? requested : null;
    await this.flushRoute(blocked);
  }
  async flushRoute(blocked = false) {
    if (!this.active || blocked || this.state.busy || this.state.loading || this._queuedRoute === null) return;
    const requested = this._queuedRoute;
    this._queuedRoute = null;
    if (requested.invalid) {
      await this.select(null);
      if (this.active) { this.state.error = "catalog_unavailable"; this.changed(); }
    } else if (this.selection !== requested.entryId) await this.select(requested.entryId);
  }
  async refresh() {
    if (!this.active) return;
    const generation = ++this.generation;
    const selection = this.selection;
    this.state.loading = true;
    this.changed();
    try {
      const result = await this.send({
        type: "my_verisure/management/catalog",
        ...(selection ? { config_entry_id: selection } : {}),
      });
      if (!this.active || generation !== this.generation) return;
      if (
        !Array.isArray(result.entries) ||
        (selection
          ? result.selected?.entry_id !== selection
          : result.selected !== null)
      )
        throw Error("catalog_scope");
      this.state.entries = result.entries;
      const previousComfort = comfortScope(this.state.selected);
      this.state.selected = result.selected;
      if (previousComfort !== comfortScope(result.selected)) this.clearComfort();
    } catch {
      if (this.active && generation === this.generation) {
        this.state.selected = null;
        this.clearComfort();
        this.state.error = "catalog_unavailable";
      }
    } finally {
      if (this.active && generation === this.generation) {
        this.state.loading = false;
        this.changed();
      }
    }
  }
  clearComfort() {
    if (this._comfortRequest && this.state.notice === "pending") this.state.notice = "";
    this._comfortRequest = null;
    this._comfortState = "unknown";
    this._comfortCurrent = null;
    this._comfortHistory = null;
  }
  comfortObservation() {
    const state = this._comfortState === "confirmed" && this.now() >= this._comfortCurrent.expires
      ? "stale" : this._comfortState;
    return { state, current: state === "confirmed" ? this._comfortCurrent : null,
      last_confirmed: state === "confirmed" ? null : this._comfortHistory };
  }
  async readComfort() {
    if (!this.active || this.state.busy || this.state.loading) return;
    const scope = comfortScope(this.state.selected);
    if (scope === null) {
      this.clearComfort();
      this.state.error = "control_unavailable";
      this.changed();
      return;
    }
    const selection = this.state.selected.entry_id;
    const request = this._comfortRequest = Symbol();
    this.state.busy = true;
    this.state.error = "";
    this.state.notice = "pending";
    this._comfortState = "pending";
    this._comfortCurrent = null;
    this.changed();
    let error = "comfort_unavailable";
    try {
      const response = await this.fetchAuth(`/api/my_verisure/comfort/${selection}`, {
        method: "POST", cache: "no-store", redirect: "error", headers: { "X-My-Verisure-Scope": scope },
      });
      if (!response.ok) {
        if (response.status === 409) error = "comfort_verification";
        if (response.status === 503) error = "comfort_paused";
        throw Error(error);
      }
      const data = scopedComfort(await response.json(), selection, scope);
      await this.refresh();
      if (!this.active) return;
      if (this._comfortRequest !== request || this.selection !== selection) {
        this.clearComfort();
        this.state.error = "control_unavailable";
        this.state.notice = "";
        return;
      }
      this._comfortCurrent = { data, observed_at: this.wall(), expires: this.now() + 300000 };
      this._comfortHistory = this._comfortCurrent;
      this._comfortState = "confirmed";
      this.state.notice = "comfort_confirmed";
    } catch {
      if (this.active && this._comfortRequest === request) {
        this._comfortState = "unconfirmed";
        this.state.error = error;
        if (error === "comfort_verification") this._comfortHistory = null;
        this.state.notice = "";
        await this.refresh();
      }
    } finally {
      if (this.active) { this._comfortRequest = null; this.state.busy = false; this.changed(); }
    }
  }
  async execute(reference, action, values) {
    if (!this.active || this.state.busy || this.state.loading) return;
    const row = this.state.selected?.devices.find(
      (row) => row.reference === reference,
    );
    if (!row || !row.actions.includes(action) || !validValues(action, values)) {
      this.state.error = "control_unavailable";
      this.changed();
      return;
    }
    this.state.busy = true;
    this.state.error = "";
    this.state.notice = "pending";
    this.changed();
    try {
      const result = await this.send({
        type: "call_service",
        domain: "my_verisure",
        service: action,
        service_data: { device_id: row.device_id, ...values },
        return_response: true,
      });
      if (
        result?.response?.outcome !== "intervention_required" &&
        !confirmedResult(action, values, result?.response)
      )
        throw Error("unconfirmed_response");
      if (this.active)
        this.state.notice =
          result?.response?.outcome === "intervention_required"
            ? "intervention_required"
            : action === "get_sensor_modes"
              ? "read_confirmed"
              : "confirmed";
    } catch {
      if (this.active) {
        this.state.error = "unconfirmed";
        this.state.notice = "";
      }
    } finally {
      if (this.active) {
        await this.refresh();
        this.state.busy = false;
        this.changed();
      }
    }
  }
  panelDelays() {
    return panelDelays(this.state.selected, this.wall());
  }
  routines() { return routineModel(this.state.selected, this.wall()); }
  history() { return historyModel(this.state.selected, this.wall()); }
  async readHistory(source, input = {}, scope = null) {
    if (!this.active || this.state.busy || this.state.loading) return;
    let intent;
    try {
      if (scope && (scope.entry !== this.state.selected?.entry_id || scope.instance !== this.history().instance)) throw Error("history_scope");
      intent = historyIntent(this.state.selected, source, input, this.wall());
    }
    catch {
      this.state.error = "history_read_required"; this.state.notice = ""; this.changed(); return;
    }
    const selection = this.selection;
    this.state.busy = true; this.state.error = ""; this.state.notice = "pending"; this.changed();
    let response, failed = false;
    try {
      const result = await this.send({ type: "call_service", domain: "my_verisure", service: intent.action,
        service_data: { config_entry_id: selection, ...intent.values }, return_response: true });
      response = result?.response;
    } catch { failed = true; }
    if (!this.active) return;
    await this.refresh();
    if (!this.active) return;
    const current = this.selection === selection && this.state.selected?.entry_id === selection
      && this.state.selected.reason === null && Array.isArray(this.state.selected.actions) && this.state.selected.actions.includes(intent.action);
    if (current && !failed && response?.outcome === "intervention_required") this.state.notice = "history_intervention_required";
    else if (current && !failed && historyConfirmed(this.state.selected, intent, response, this.wall())) this.state.notice = "history_read_received";
    else { this.state.error = "history_unconfirmed"; this.state.notice = ""; }
    this.state.busy = false; this.changed();
  }
  async manageRoutine(operation, input, scope = null) {
    if (!this.active || this.state.busy || this.state.loading) return;
    let intent;
    try {
      if (scope && (scope.entry !== this.state.selected?.entry_id || scope.instance !== this.routines().instance)) throw Error("routine_scope");
      intent = routineIntent(this.state.selected, operation, input, this.wall());
    }
    catch (error) {
      this.state.error = ["routine_invalid_schedule", "routine_invalid_creation"].includes(error.message) ? error.message : "routine_refresh_required";
      this.state.notice = ""; this.changed(); return;
    }
    const selection = this.selection;
    this.state.busy = true; this.state.error = ""; this.state.notice = "pending"; this.changed();
    let response, failed = false;
    try {
      const result = await this.send({ type: "call_service", domain: "my_verisure", service: intent.action,
        service_data: { config_entry_id: selection, ...intent.values }, return_response: true });
      response = result?.response;
    } catch { failed = true; }
    if (!this.active) return;
    await this.refresh();
    if (!this.active) return;
    const current = this.selection === selection && this.state.selected?.entry_id === selection
      && this.state.selected.reason === null && Array.isArray(this.state.selected.actions) && this.state.selected.actions.includes(intent.action);
    if (current && !failed && response?.outcome === "intervention_required") this.state.notice = "routine_intervention_required";
    else if (current && !failed && routineConfirmed(this.state.selected, intent, response, this.wall()))
      this.state.notice = operation === "read" ? "routine_read_received" : "routine_saved";
    else { this.state.error = "routine_unconfirmed"; this.state.notice = ""; }
    this.state.busy = false; this.changed();
  }
  async readPanelDelays() {
    if (!this.active || this.state.busy || this.state.loading) return;
    if (!delayAllowed(this.state.selected, "get_entry_exit_delays")) {
      this.state.error = "control_unavailable";
      this.changed();
      return;
    }
    await this._executePanelDelay("get_entry_exit_delays", {});
  }
  async readContacts() {
    await this._readCatalogObservation("get_contact_states", contactsAllowed, contactReadConfirmed, "contacts_read_confirmed");
  }
  async readRemoteRevision() {
    await this._readCatalogObservation(REMOTE_REVISION_ACTION, remoteRevisionAllowed, remoteRevisionConfirmed, "remote_revision_received");
  }
  async downloadRemoteRevision(fetchReport, save, routeCurrent) {
    if (!this.active || this.state.busy || this.state.loading) return;
    const intent = remoteRevisionReport(this.state.selected, this.wall());
    if (!intent) return;
    const current = () => this.active && routeCurrent()
      && remoteRevisionReport(this.state.selected, this.wall())?.reference === intent.reference;
    this.state.busy = true;
    this.state.error = "";
    this.state.notice = "pending";
    this.changed();
    try {
      const result = await fetchRemoteRevisionReport(intent, fetchReport);
      if (current()) {
        if (result.blob) save(result.blob, result.filename);
        this.state.notice = result.notice || "report_downloaded";
      } else this.state.notice = "";
    } catch {
      this.state.notice = "";
      if (current()) this.state.error = "report_unavailable";
    } finally {
      if (this.active) { this.state.busy = false; this.changed(); }
    }
  }
  async _readCatalogObservation(service, allowed, confirmed, notice) {
    if (!this.active || this.state.busy || this.state.loading) return;
    if (!allowed(this.state.selected)) {
      this.state.error = "control_unavailable";
      this.changed();
      return;
    }
    const entry = this.selection;
    this.state.busy = true;
    this.state.error = "";
    this.state.notice = "pending";
    this.changed();
    let response;
    try {
      const result = await this.send({ type: "call_service", domain: "my_verisure", service,
        service_data: { config_entry_id: entry }, return_response: true });
      response = result?.response;
    } catch { /* The refresh exposes the authoritative unknown or unconfirmed state. */ }
    if (!this.active) return;
    await this.refresh();
    if (!this.active) return;
    const current = this.state.selected?.entry_id === entry;
    if (current && allowed(this.state.selected) && response?.outcome === "intervention_required") {
      this.state.notice = "intervention_required";
    } else if (current && confirmed(this.state.selected, response, this.wall())) {
      this.state.notice = notice;
    } else {
      this.state.error = "unconfirmed";
      this.state.notice = "";
    }
    this.state.busy = false;
    this.changed();
  }
  async editPanelDelay(reference, field, option, expected) {
    if (!this.active || this.state.busy || this.state.loading) return;
    let change;
    try { change = delayChange(this.state.selected, reference, field, option, expected, this.wall()); }
    catch {
      this.state.error = "delay_refresh_required";
      this.changed();
      return;
    }
    await this._executePanelDelay(change.action, change.values);
  }
  async _executePanelDelay(action, values) {
    const selection = this.selection;
    this.state.busy = true;
    this.state.error = "";
    this.state.notice = "pending";
    this.changed();
    let response, failed = false;
    try {
      const result = await this.send({ type: "call_service", domain: "my_verisure", service: action,
        service_data: { config_entry_id: selection, ...values }, return_response: true });
      response = result?.response;
    } catch { failed = true; }
    if (!this.active) return;
    await this.refresh();
    if (!this.active) return;
    if (this.selection === selection && this.state.selected?.entry_id === selection && delayAllowed(this.state.selected, action)
        && !failed && response?.outcome === "intervention_required") this.state.notice = "intervention_required";
    else if (!failed && this.selection === selection && this.state.selected?.entry_id === selection
        && delayConfirmed(this.state.selected, action, values, response, this.wall()))
      this.state.notice = action === "get_entry_exit_delays" ? "read_confirmed" : "confirmed";
    else { this.state.error = "unconfirmed"; this.state.notice = ""; }
    this.state.busy = false;
    this.changed();
  }
}

function confirmedResult(action, values, result) {
  if (!result || typeof result !== "object" || Array.isArray(result))
    return false;
  const keys = Object.keys(result);
  if (action === "rename_device")
    return keys.length === 1 && result.alias === values.alias;
  if (action === "set_device_chime")
    return keys.length === 1 && result.enabled === values.enabled;
  if (
    keys.length !== 3 ||
    !["partial_day", "partial_night", "total"].every((key) =>
      Object.hasOwn(result, key),
    )
  )
    return false;
  if (action === "get_sensor_modes")
    return (
      result.total !== false &&
      Object.values(result).every(
        (value) => value === null || typeof value === "boolean",
      )
    );
  return (
    result.total === true &&
    Object.values(result).every((value) => typeof value === "boolean") &&
    Object.entries(values).every(([key, value]) => result[key] === value)
  );
}

function validValues(action, values) {
  if (!values || typeof values !== "object" || Array.isArray(values))
    return false;
  const keys = Object.keys(values);
  switch (action) {
    case "rename_device":
      return (
        keys.length === 1 &&
        keys[0] === "alias" &&
        typeof values.alias === "string" &&
        /^[a-zA-Z0-9 ]{1,11}$/.test(values.alias) &&
        !!values.alias.trim()
      );
    case "get_sensor_modes":
      return keys.length === 0;
    case "set_sensor_modes":
      return (
        keys.length > 0 &&
        keys.every(
          (key) =>
            ["partial_day", "partial_night"].includes(key) &&
            typeof values[key] === "boolean",
        )
      );
    case "set_device_chime":
      return (
        keys.length === 1 &&
        keys[0] === "enabled" &&
        typeof values.enabled === "boolean"
      );
    default:
      return false;
  }
}
