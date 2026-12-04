import { exact, PrivateRestFlow, record } from "./private-rest-flow.js";

const review = "key_tracking_review";
const phone = "key_tracking_phone", verify = "key_tracking_verify";
const followupPhone = "key_tracking_followup_phone", followupVerify = "key_tracking_followup_verify";
const next = { open: [review], [review]: [review, phone, followupPhone], [phone]: [phone, verify],
  [verify]: [verify, followupPhone], [followupPhone]: [followupPhone, followupVerify], [followupVerify]: [followupVerify] };
const editableKeys = ["controlled", "email", "push"];
const failures = new Set(["management_disabled", "key_tracking_unavailable", "key_tracking_expired", "key_tracking_paused",
  "key_tracking_partial", "key_tracking_sms_unconfirmed"]);
const phoneStep = step => step === phone || step === followupPhone;

function maskedChoices(field) {
  const choices = field.selector?.select?.options;
  if (field.name !== "phone_id" || !Array.isArray(choices) || !choices.length || choices.length > 16) throw Error("tracking_phones");
  const ids = new Set();
  return choices.map(option => {
    if (!exact(option, ["value", "label"]) || typeof option.value !== "string" || !/^(?:[0-9]|1[0-5])$/.test(option.value)
      || ids.has(option.value) || typeof option.label !== "string" || !/^••••\d{2,4}$/.test(option.label)) throw Error("tracking_phone");
    ids.add(option.value);
    return [option.value, option.label];
  });
}

function reviewFields(result, fields) {
  const raw = result.description_placeholders?.snapshot;
  if (typeof raw !== "string" || raw.length > 1024) throw Error("tracking_snapshot");
  const snapshot = JSON.parse(raw);
  if (!Array.isArray(snapshot) || snapshot.length !== 4 || typeof snapshot[0] !== "string" || !snapshot[0]
    || [...snapshot[0]].length > 128 || snapshot.slice(1).some(value => typeof value !== "boolean")) throw Error("tracking_snapshot");
  const [alias, controlled, email, push] = snapshot;
  const settings = { controlled, email, push };
  const editable = fields.length === 4 ? editableKeys : editableKeys.slice(1);
  const defaults = { ...Object.fromEntries(editable.map(key => [key, settings[key]])), tracking_confirm: false };
  if ((fields.length === 3 && !controlled) || fields.length !== Object.keys(defaults).length
    || new Set(fields.map(field => field?.name)).size !== fields.length
    || fields.some(field => !record(field) || !Object.hasOwn(defaults, field.name) || field.type !== "boolean" || field.default !== defaults[field.name]))
    throw Error("tracking_fields");
  return { alias, settings, editable };
}

export class KeyTrackingFlow extends PrivateRestFlow {
  constructor(request, changed, open, now = () => performance.now()) {
    super(request, changed, now, "key_tracking");
    this.open = open;
  }
  _empty() { return { entryId: null, deviceId: null, step: null, alias: null, settings: null, editable: [], options: [],
    primaryAccepted: false, busy: false, error: "", notice: "" }; }
  start(entry, device) { return this.startTarget(entry, device, this.open); }
  cancel(error = "") { return super.cancel(this.state.primaryAccepted ? "key_tracking_partial" : error); }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const confirmed = result.reason === "key_tracking_saved" && [review, verify, followupVerify].includes(previous);
      this.id = null;
      this.state = { ...this._empty(), notice: confirmed ? "key_tracking_saved" : "",
        error: confirmed ? "" : failures.has(result.reason) ? result.reason : "key_tracking_unconfirmed" };
      return;
    }
    const fields = result.data_schema, step = result.step_id;
    if (result.type !== "form" || !next[previous].includes(step) || !Array.isArray(fields)) throw Error("tracking_form");
    const hasErrors = record(result.errors) && Object.keys(result.errors).length > 0;
    if (step === previous && !hasErrors) throw Error("tracking_repeat");
    let choices = [];
    if (step === review) Object.assign(this.state, reviewFields(result, fields));
    else {
      if (fields.length !== 1 || !record(fields[0])) throw Error("tracking_field");
      const field = fields[0];
      if (phoneStep(step)) choices = maskedChoices(field);
      else if (field.name !== "otp_code" || field.selector?.text?.type !== "password") throw Error("tracking_code");
    }
    const primaryAccepted = step === followupPhone || step === followupVerify;
    Object.assign(this.state, { step, options: choices, primaryAccepted, error: hasErrors ? "key_tracking_input_invalid" : "",
      notice: step === followupVerify ? "key_tracking_followup_sms_sent" : step === verify ? "key_tracking_sms_sent" : "" });
  }
  _valid(values) {
    const step = this.state.step;
    if (step === review) {
      const { editable, settings } = this.state;
      return exact(values, [...editable, "tracking_confirm"]) && values.tracking_confirm === true
        && editable.every(key => typeof values[key] === "boolean")
        && editable.some(key => values[key] !== settings[key])
        && (values.controlled !== false || values.email === settings.email && values.push === settings.push);
    }
    if (phoneStep(step)) return exact(values, ["phone_id"]) && this.state.options.some(([id]) => id === values.phone_id);
    return exact(values, ["otp_code"]) && typeof values.otp_code === "string" && /^\d{6}$/.test(values.otp_code);
  }
}
