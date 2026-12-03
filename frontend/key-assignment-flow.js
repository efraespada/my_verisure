import { exact, PrivateRestFlow, record } from "./private-rest-flow.js";

const select = "key_assignment_user", review = "key_assignment_review";
const phone = "key_assignment_phone", code = "key_assignment_verify";
const next = { open: [select], [select]: [select, review], [review]: [review, phone], [phone]: [phone, code], [code]: [code] };
const failures = new Set(["management_disabled", "key_assignment_unavailable", "key_assignment_no_users", "key_assignment_expired", "key_assignment_paused", "key_assignment_sms_unconfirmed"]);
const label = value => typeof value === "string" && value.length > 0 && value.length <= 300;

function options(field, name, maximum, idPattern, labelFits) {
  const choices = field.selector?.select?.options;
  if (field.name !== name || !Array.isArray(choices) || !choices.length || choices.length > maximum) throw Error("assignment_choices");
  const ids = new Set();
  return choices.map(option => {
    if (!exact(option, ["value", "label"]) || typeof option.value !== "string" || !idPattern.test(option.value)
      || ids.has(option.value) || !labelFits(option.label)) throw Error("assignment_choice");
    ids.add(option.value);
    return [option.value, option.label];
  });
}

export class KeyAssignmentFlow extends PrivateRestFlow {
  constructor(request, changed, open, now = () => performance.now()) {
    super(request, changed, now, "key_assignment");
    this.open = open;
  }
  _empty() { return { entryId: null, deviceId: null, step: null, alias: null, previous: null, destination: null, options: [], busy: false, error: "", notice: "" }; }
  start(entry, device) { return this.startTarget(entry, device, this.open); }
  _submitted(values) {
    if (this.state.step === select) this.state.destination = this.state.options.find(([id]) => id === values.assignment_user)[1];
  }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const confirmed = result.reason === "key_assignment_saved" && [review, code].includes(previous);
      this.id = null;
      this.state = { ...this._empty(), notice: confirmed ? "key_assignment_saved" : "",
        error: confirmed ? "" : failures.has(result.reason) ? result.reason : "key_assignment_unconfirmed" };
      return;
    }
    const fields = result.data_schema, step = result.step_id;
    if (result.type !== "form" || !next[previous].includes(step) || !Array.isArray(fields) || fields.length !== 1 || !record(fields[0])) throw Error("assignment_form");
    const hasErrors = record(result.errors) && Object.keys(result.errors).length > 0;
    if (previous === step && !hasErrors) throw Error("assignment_repeat");
    const field = fields[0];
    let choices = [];
    if ([select, review].includes(step)) {
      const raw = result.description_placeholders?.assignment;
      if (typeof raw !== "string" || raw.length > 3500) throw Error("assignment_labels");
      const details = JSON.parse(raw);
      if (!Array.isArray(details) || details.length !== 3 || !label(details[0]) || details[1] !== null && !label(details[1])) throw Error("assignment_labels");
      const [alias, holder, destination] = details;
      if (step === select) {
        if (destination !== null) throw Error("assignment_destination");
        choices = options(field, "assignment_user", 256, /^[a-f0-9]{64}$/, label);
        Object.assign(this.state, { alias, previous: holder, destination: null });
      } else if (alias !== this.state.alias || holder !== this.state.previous || destination !== this.state.destination
        || field.name !== "assignment_confirm" || field.type !== "boolean") throw Error("assignment_review");
    } else if (step === phone) {
      choices = options(field, "phone_id", 16, /^(?:[0-9]|1[0-5])$/, value => typeof value === "string" && /^••••\d{2,4}$/.test(value));
    } else if (field.name !== "otp_code" || field.selector?.text?.type !== "password") throw Error("assignment_code");
    Object.assign(this.state, { step, options: choices, error: hasErrors ? "key_assignment_input_invalid" : "",
      notice: step === code ? "key_assignment_sms_sent" : "" });
  }
  _valid(values) {
    switch (this.state.step) {
      case select: return exact(values, ["assignment_user"]) && this.state.options.some(([id]) => id === values.assignment_user);
      case review: return exact(values, ["assignment_confirm"]) && values.assignment_confirm === true;
      case phone: return exact(values, ["phone_id"]) && this.state.options.some(([id]) => id === values.phone_id);
      default: return exact(values, ["otp_code"]) && typeof values.otp_code === "string" && /^\d{6}$/.test(values.otp_code);
    }
  }
}
