import { exact, PrivateRestFlow, record } from "./private-rest-flow.js";

const read = "inbox_mark_read", unread = "inbox_mark_unread";
const phone = "inbox_read_phone", verify = "inbox_read_verify";
const review = step => step === read || step === unread;
const allowed = { open: [read, unread], [read]: [read, phone], [unread]: [unread, phone],
  [phone]: [phone, verify], [verify]: [verify] };
const errors = new Set(["inbox_read_unavailable", "inbox_read_expired", "inbox_read_accepted", "inbox_read_sms_unconfirmed",
  "inbox_read_intervention", "inbox_read_paused", "management_disabled"]);

function phoneOptions(items) {
  if (!Array.isArray(items) || !items.length || items.length > 16) throw Error("inbox_phone");
  const seen = new Set();
  return items.map(item => {
    if (!exact(item, ["value", "label"]) || typeof item.value !== "string" || !/^(?:[0-9]|1[0-5])$/.test(item.value)
      || typeof item.label !== "string" || !/^••••\d{2,4}$/.test(item.label) || seen.has(item.value)) throw Error("inbox_phone");
    seen.add(item.value);
    return [item.value, item.label];
  });
}

export class InboxReadFlow extends PrivateRestFlow {
  constructor(request, changed, open, now = () => performance.now()) {
    super(request, changed, now, "inbox_read");
    this.open = open;
  }
  _empty() { return { entryId: null, step: null, message: "", date: "", options: [], busy: false, error: "", notice: "" }; }
  start(entry, selection) { return this.startSelection(entry, selection, this.open); }
  reconcile(selected) {
    if (this.state.entryId && (selected?.entry_id !== this.state.entryId || selected.reason !== null
      || !selected.private_actions?.includes("inbox_read_state"))) this.cancel("inbox_read_unavailable");
  }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const saved = result.reason === "inbox_read_saved" && (review(previous) || previous === verify);
      this.id = null;
      this.state = { ...this._empty(), notice: saved ? "inbox_read_saved" : "",
        error: saved ? "" : errors.has(result.reason) ? result.reason : "inbox_read_unconfirmed" };
      return;
    }
    const step = result.step_id, fields = result.data_schema;
    if (result.type !== "form" || !allowed[previous].includes(step) || !Array.isArray(fields)
      || fields.length !== 1 || !record(fields[0])) throw Error("inbox_form");
    const field = fields[0], invalid = record(result.errors) && Object.keys(result.errors).length > 0;
    if (step === previous && !invalid) throw Error("inbox_repeat");
    let options = [];
    if (review(step)) {
      const info = result.description_placeholders;
      if (field.name !== "inbox_confirm" || field.type !== "boolean" || field.default !== false
        || !record(info) || typeof info.message !== "string" || [...info.message].length > 256
        || typeof info.date !== "string" || !info.date.trim() || [...info.date].length > 64) throw Error("inbox_review");
      Object.assign(this.state, { message: info.message, date: info.date });
    } else if (step === phone) {
      if (field.name !== "phone_id") throw Error("inbox_phone");
      options = phoneOptions(field.selector?.select?.options);
    } else if (field.name !== "otp_code" || field.selector?.text?.type !== "password") throw Error("inbox_code");
    Object.assign(this.state, { step, options, error: invalid ? "inbox_read_input_invalid" : "",
      notice: step === verify ? "inbox_read_sms_sent" : "" });
  }
  _valid(values) {
    const step = this.state.step;
    if (review(step)) return exact(values, ["inbox_confirm"]) && values.inbox_confirm === true;
    if (step === phone) return exact(values, ["phone_id"]) && this.state.options.some(([id]) => id === values.phone_id);
    return exact(values, ["otp_code"]) && typeof values.otp_code === "string" && /^\d{6}$/.test(values.otp_code);
  }
}
