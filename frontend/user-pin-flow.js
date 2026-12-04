import { PrivateRestFlow, record, exact } from "./private-rest-flow.js";

const phone = step => /^user_pin_(read|preflight|write|status|readback)_phone$/.test(step);
const code = step => /^user_pin_(read|preflight|write|status|readback)_verify$/.test(step) || step === "user_pin_write_resume";
const escape = value => value.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g, ch => "\\" + ch);
const failures = new Set(["management_disabled", ...["unavailable", "changes_unavailable", "expired", "unconfirmed", "conflict", "readback_unconfirmed", "operation_unconfirmed", "paused", "paused_after_write"].map(key => "user_pin_" + key)]);
const optionalText = value => value === null || typeof value === "string" && [...value].length <= 128 && !/[\p{C}\p{Z}]/u.test(value.replaceAll(" ", ""));
const optionalBool = value => value === null || typeof value === "boolean";

function literal(encoded) {
  if (typeof encoded !== "string" || encoded.length > 2048) throw Error("pin_literal");
  const parsed = JSON.parse(encoded.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~:/])/g, "$1"));
  if (escape(JSON.stringify(parsed)) !== encoded) throw Error("pin_literal");
  return parsed;
}

export class UserPinFlow extends PrivateRestFlow {
  constructor(request, changed, now = () => performance.now()) { super(request, changed, now, "user_pin"); }
  _empty() { return { entryId: null, mode: null, step: null, receipt: 0, busy: false, options: [], details: null, review: null, error: "", notice: "" }; }
  _submitted() { Object.assign(this.state, { step: null, options: [], details: null, review: null }); }
  async reconcile(selected) {
    if (this.state.entryId && (selected?.reason !== null || selected.entry_id !== this.state.entryId
      || !Array.isArray(selected.private_actions) || !selected.private_actions.includes("user_pin_" + this.state.mode))) {
      await this.cancel("user_pin_expired");
    }
  }
  _allowed(previous, next) {
    const transitions = {
      open: ["user_pin_read_phone", "user_pin_select"],
      user_pin_select: [this.state.mode === "read" ? "user_pin_view" : "user_pin_edit"],
      user_pin_edit: ["user_pin_review"],
      user_pin_review: ["user_pin_preflight_phone", "user_pin_write_phone", "user_pin_status_phone", "user_pin_readback_phone"],
      user_pin_read_verify: ["user_pin_select"],
      user_pin_preflight_verify: ["user_pin_write_phone", "user_pin_status_phone", "user_pin_readback_phone", "user_pin_write_resume"],
      user_pin_write_verify: ["user_pin_preflight_phone", "user_pin_status_phone", "user_pin_readback_phone"],
      user_pin_write_resume: ["user_pin_status_phone", "user_pin_readback_phone"],
      user_pin_status_verify: ["user_pin_status_phone", "user_pin_readback_phone"],
    };
    return phone(previous) ? next === previous.replace(/_phone$/, "_verify") : (transitions[previous] ?? []).includes(next);
  }
  _receive(result, previous) {
    this._adopt(result);
    if (result.type === "abort") {
      const completed = this.state.mode === "change" && result.reason === "user_pin_operation_confirmed"
        && ["user_pin_review", "user_pin_preflight_verify", "user_pin_write_verify", "user_pin_write_resume", "user_pin_status_verify", "user_pin_readback_verify"].includes(previous);
      const hidden = this.state.mode === "read" && previous === "user_pin_view" && result.reason === "user_pin_closed";
      const empty = ["open", "user_pin_read_verify"].includes(previous) && result.reason === "user_pin_empty";
      this.id = null;
      this.state = { ...this._empty(), notice: completed ? "user_pin_operation_confirmed" : empty ? "user_pin_empty" : "",
        error: completed || hidden || empty ? "" : failures.has(result.reason) ? result.reason : "user_pin_unconfirmed" };
      return;
    }
    const errors = record(result.errors) && Object.keys(result.errors).length > 0;
    if (result.type !== "form" || !Array.isArray(result.data_schema)
      || (previous === result.step_id ? !errors : !this._allowed(previous, result.step_id))) throw Error("pin_step");
    const names = result.data_schema.map(field => field.name).sort().join(), step = result.step_id;
    let options = [], details = null, review = null;
    if (step === "user_pin_select" || phone(step)) {
      options = result.data_schema[0]?.selector?.select?.options;
      const users = step === "user_pin_select", limit = users ? 256 : 16;
      if (names !== (users ? "user_ref" : "phone_id") || !Array.isArray(options) || !options.length || options.length > limit) throw Error("pin_choices");
      const ids = new Set(), labels = new Set();
      options = options.map(option => {
        if (!exact(option, ["value", "label"]) || typeof option.value !== "string" || !/^(?:0|[1-9][0-9]{0,2})$/.test(option.value) || Number(option.value) >= limit || ids.has(option.value)
          || typeof option.label !== "string" || option.label.length > 1024 || /\p{C}/u.test(option.label) || labels.has(option.label)
          || !users && !/^[•*xX…\s+-]+[0-9]{2,4}$/.test(option.label)) throw Error("pin_choice");
        ids.add(option.value); labels.add(option.label); return [option.value, option.label];
      });
    } else if (step === "user_pin_view") {
      if (names || errors || !exact(result.description_placeholders, ["alias", "role", "has_pin", "app_access", "assignments"])) throw Error("pin_details");
      details = Object.fromEntries(Object.entries(result.description_placeholders).map(([key, value]) => [key, literal(value)]));
      if (!optionalText(details.alias) || !optionalText(details.role) || !optionalBool(details.has_pin) || !optionalBool(details.app_access)
        || !Number.isInteger(details.assignments) || details.assignments < 0 || details.assignments > 4) throw Error("pin_details");
    } else if (step === "user_pin_edit") {
      if (names !== "pin_repeat,pin_value" || result.data_schema.some(field => field.selector?.text?.type !== "password")) throw Error("pin_edit");
    } else if (step === "user_pin_review") {
      if (names !== "pin_confirm" || result.data_schema[0].type !== "boolean" || !exact(result.description_placeholders, ["alias", "duress"])) throw Error("pin_review");
      review = Object.fromEntries(Object.entries(result.description_placeholders).map(([key, value]) => [key, literal(value)]));
      if (!optionalText(review.alias) || typeof review.duress !== "string" || !/^[0-9]{4}$/.test(review.duress)) throw Error("pin_review");
    } else if (!code(step) || names !== "otp_code" || result.data_schema[0].selector?.text?.type !== "password") throw Error("pin_code");
    Object.assign(this.state, { step, receipt: ++this.revision, options, details, review, error: errors ? "user_pin_input_invalid" : "",
      notice: code(step) ? step === "user_pin_write_resume" ? "user_pin_previous_sms" : "user_pin_sms_sent" : "" });
  }
  _valid(values) {
    if (!record(values)) return false;
    const step = this.state.step;
    if (step === "user_pin_view") return exact(values, []);
    if (step === "user_pin_edit") return exact(values, ["pin_value", "pin_repeat"]) && typeof values.pin_value === "string"
      && /^[0-9]{4}$/.test(values.pin_value) && !["0000", "0123", "1111", "1234"].includes(values.pin_value) && values.pin_repeat === values.pin_value;
    if (step === "user_pin_review") return exact(values, ["pin_confirm"]) && values.pin_confirm === true;
    if (step === "user_pin_select" || phone(step)) {
      const name = step === "user_pin_select" ? "user_ref" : "phone_id";
      return exact(values, [name]) && this.state.options.some(([id]) => id === values[name]);
    }
    return code(step) && exact(values, ["otp_code"]) && typeof values.otp_code === "string" && /^[0-9]{6,8}$/.test(values.otp_code);
  }
}
