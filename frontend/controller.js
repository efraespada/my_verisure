// Presentation state only. HA services and core policies remain authoritative.
export class PanelController {
  constructor(send, changed) {
    this.send = send;
    this.changed = changed;
    this.active = true;
    this.selection = null;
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
  }
  async select(id) {
    if (!this.active || this.state.busy) return;
    this.selection = id || null;
    this.state.selected = null;
    this.state.error = "";
    this.state.notice = "";
    await this.refresh();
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
      this.state.selected = result.selected;
    } catch {
      if (this.active && generation === this.generation) {
        this.state.selected = null;
        this.state.error = "catalog_unavailable";
      }
    } finally {
      if (this.active && generation === this.generation) {
        this.state.loading = false;
        this.changed();
      }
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
