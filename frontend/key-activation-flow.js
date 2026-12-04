import { exact, PrivateRestFlow, record } from "./private-rest-flow.js";

const enable = "key_activation_enable", disable = "key_activation_disable";
const phone = "key_activation_phone", code = "key_activation_verify";
const trackingPhone = "key_activation_tracking_phone", trackingCode = "key_activation_tracking_verify";
const review = [enable, disable];
const phones = [phone, trackingPhone];
const next = { open: review, [enable]: [enable, phone, trackingPhone], [disable]: [disable, phone, trackingPhone],
  [phone]: [phone, code], [code]: [code, trackingPhone], [trackingPhone]: [trackingPhone, trackingCode], [trackingCode]: [trackingCode] };
const failures = new Set(["management_disabled", "key_activation_unavailable", "key_activation_expired",
  "key_activation_paused", "key_activation_sms_unconfirmed", "key_activation_tracking_unconfirmed"]);

export class KeyActivationFlow extends PrivateRestFlow {
  constructor(request, changed, open, now = () => performance.now()) {
    super(request, changed, now, "key_activation");
    this.open = open;
  }
  _empty() { return { entryId: null, deviceId: null, step: null, alias: null, active: null, options: [], busy: false, error: "", notice: "" }; }
  start(entry, device) { return this.startTarget(entry, device, this.open); }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const direction = this.state.active;
      const expected = direction === true ? "key_activation_enabled" : "key_activation_disabled";
      const confirmed = direction !== null && result.reason === expected && [...review, code, trackingCode].includes(previous);
      this.id = null;
      this.state = { ...this._empty(), notice: confirmed ? expected : "", error: confirmed ? ""
        : failures.has(result.reason) ? result.reason : "key_activation_unconfirmed" };
      return;
    }
    const fields = result.data_schema;
    const step = result.step_id;
    if (result.type !== "form" || !next[previous].includes(step) || !Array.isArray(fields) || fields.length !== 1) throw Error("activation_form");
    const hasErrors = record(result.errors) && Object.keys(result.errors).length > 0;
    if (previous === step && !hasErrors) throw Error("activation_repeat");
    const field = fields[0];
    let options = [];
    if (review.includes(step)) {
      if (field.name !== "key_activation_confirm" || field.type !== "boolean") throw Error("activation_confirm");
      const raw = result.description_placeholders?.key_alias;
      if (typeof raw !== "string" || raw.length > 768) throw Error("activation_alias");
      const alias = JSON.parse(raw);
      if (alias !== null && (typeof alias !== "string" || alias.length > 256)) throw Error("activation_alias");
      this.state.alias = alias;
      this.state.active = step === enable;
    } else if (phones.includes(step)) {
      const choices = field.selector?.select?.options;
      if (field.name !== "phone_id" || !Array.isArray(choices) || !choices.length || choices.length > 16) throw Error("activation_phones");
      const ids = new Set();
      options = choices.map(option => {
        if (!exact(option, ["value", "label"]) || typeof option.value !== "string" || !/^(?:[0-9]|1[0-5])$/.test(option.value)
            || ids.has(option.value) || typeof option.label !== "string" || !/^••••\d{2,4}$/.test(option.label)) throw Error("activation_phone");
        ids.add(option.value);
        return [option.value, option.label];
      });
    } else if (field.name !== "otp_code" || field.selector?.text?.type !== "password") throw Error("activation_code");
    Object.assign(this.state, { step, options, error: hasErrors ? "key_activation_input_invalid" : "",
      notice: step === code ? "key_activation_sms_sent" : step === trackingCode ? "key_activation_tracking_sms_sent" : "" });
  }
  _valid(values) {
    const step = this.state.step;
    if (review.includes(step)) return exact(values, ["key_activation_confirm"]) && values.key_activation_confirm === true;
    if (phones.includes(step)) return exact(values, ["phone_id"]) && this.state.options.some(([id]) => id === values.phone_id);
    return exact(values, ["otp_code"]) && typeof values.otp_code === "string" && /^\d{6}$/.test(values.otp_code);
  }
}
