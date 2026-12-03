// Independent invented private REST responses; no production policy imports.
const escaped = value => JSON.stringify(value).replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g, ch => "\\" + ch);

export class UserPinFixture {
  constructor() {
    this.scenario = "standard"; this.changes = false;
    this.reads = this.writeAttempts = this.accepted = this.statusAttempts = this.sends = this.acks = this.confirmed = 0;
    const alias = "<literal> [user](https://example.invalid/)";
    this.users = {
      "synthetic-one": [{ alias, role: "OWNER", has_pin: true, app_access: false, assignments: 0 },
        { alias, role: null, has_pin: null, app_access: null, assignments: 1 }],
      "synthetic-two": [{ alias, role: "OWNER", has_pin: true, app_access: false, assignments: 0 },
        { alias, role: null, has_pin: null, app_access: null, assignments: 1 },
        { alias: "Second synthetic user", role: "ADMIN", has_pin: false, app_access: true, assignments: 2 }],
    };
  }
  result(id, flow, step, data_schema = [], description_placeholders = {}, errors = {}) {
    flow.step = step;
    return { type: "form", handler: "my_verisure", flow_id: id, step_id: step, data_schema, description_placeholders, errors };
  }
  abort(id, reason) { return { type: "abort", handler: "my_verisure", flow_id: id, reason }; }
  phone(id, flow, phase) {
    return this.result(id, flow, `user_pin_${phase}_phone`, [{ name: "phone_id", selector: { select: {
      options: [{ value: "0", label: "••••08" }, { value: "1", label: "••••19" }],
    } } }]);
  }
  code(id, flow, phase) {
    return this.result(id, flow, phase === "write_resume" ? "user_pin_write_resume" : `user_pin_${phase}_verify`,
      [{ name: "otp_code", selector: { text: { type: "password" } } }]);
  }
  select(id, flow, errors = {}) {
    if (flow.scenario === "empty") return this.abort(id, "user_pin_empty");
    return this.result(id, flow, "user_pin_select", [{ name: "user_ref", selector: { select: {
      options: this.users[flow.entryId].map((user, index) => ({ value: String(index), label: `${index + 1} · ${JSON.stringify(user.alias)}` })),
    } } }], {}, errors);
  }
  write(id, flow) {
    this.writeAttempts++;
    return flow.scenario === "no_sms" ? this.accept(id, flow) : this.phone(id, flow, "write");
  }
  accept(id, flow) {
    this.accepted++; this.users[flow.entryId][flow.user].has_pin = true;
    this.statusAttempts++;
    if (flow.scenario === "status_failure") return this.abort(id, "user_pin_operation_unconfirmed");
    return ["standard", "all_sms", "nested"].includes(flow.scenario) ? this.phone(id, flow, "status") : this.readback(id, flow);
  }
  readback(id, flow) {
    this.reads++;
    if (flow.scenario === "readback_failure") return this.abort(id, "user_pin_readback_unconfirmed");
    if (["standard", "all_sms", "nested"].includes(flow.scenario)) return this.phone(id, flow, "readback");
    this.confirmed++;return this.abort(id, "user_pin_operation_confirmed");
  }
  step(id, flow, values) {
    if (flow.step === "user_pin") {
      if (!["user_pin_read", ...(this.changes ? ["user_pin_change"] : [])].includes(values.next_step_id)) throw Error("Synthetic PIN mode unavailable");
      flow.mode = values.next_step_id.slice(9);flow.scenario = this.scenario;flow.deadline = performance.now() + 300000;this.reads++;
      return flow.scenario === "all_sms" ? this.phone(id, flow, "read") : this.select(id, flow);
    }
    if (performance.now() >= flow.deadline) return this.abort(id, "user_pin_expired");
    if (flow.step === "user_pin_select") {
      if (!/^(?:0|1|2)$/.test(values.user_ref) || !this.users[flow.entryId][values.user_ref]) throw Error("Synthetic user unavailable");
      flow.user = Number(values.user_ref);const user = this.users[flow.entryId][flow.user];
      if (flow.mode === "read") return this.result(id, flow, "user_pin_view", [], Object.fromEntries(Object.entries(user).map(([key, value]) => [key, escaped(value)])));
      if (user.has_pin === null || user.role === null) return this.select(id, flow, { base: "user_pin_input_invalid" });
      return this.result(id, flow, "user_pin_edit", ["pin_value", "pin_repeat"].map(name => ({ name, selector: { text: { type: "password" } } })));
    }
    if (flow.step === "user_pin_view") return this.abort(id, "user_pin_closed");
    if (flow.step === "user_pin_edit") {
      if (!/^[0-9]{4}$/.test(values.pin_value) || ["0000", "0123", "1111", "1234"].includes(values.pin_value) || values.pin_value !== values.pin_repeat) throw Error("Synthetic PIN input invalid");
      return this.result(id, flow, "user_pin_review", [{ name: "pin_confirm", type: "boolean" }], {
        alias: escaped(this.users[flow.entryId][flow.user].alias), duress: escaped(values.pin_value.slice(0, 3) + ((Number(values.pin_value[3]) + 2) % 10)),
      });
    }
    if (flow.step === "user_pin_review") {
      if (values.pin_confirm !== true) throw Error("Synthetic PIN review required");
      this.reads++;
      if (flow.scenario === "conflict") return this.abort(id, "user_pin_conflict");
      return flow.scenario === "all_sms" ? this.phone(id, flow, "preflight") : this.write(id, flow);
    }
    if (flow.step.endsWith("_phone")) {
      if (!["0", "1"].includes(values.phone_id)) throw Error("Synthetic destination unavailable");
      this.sends++;
      if (flow.scenario === "send_failure") return this.abort(id, "user_pin_unconfirmed");
      this.acks++; return this.code(id, flow, flow.step.slice(9, -6));
    }
    if (!/^[0-9]{6,8}$/.test(values.otp_code)) throw Error("Synthetic code invalid");
    if (flow.step === "user_pin_read_verify") { this.reads++;return this.select(id, flow); }
    if (flow.step === "user_pin_preflight_verify") { this.reads++;return flow.heldWrite ? this.code(id, flow, "write_resume") : this.write(id, flow); }
    if (flow.step === "user_pin_status_verify") { this.statusAttempts++;return this.readback(id, flow); }
    if (flow.step === "user_pin_readback_verify") { this.reads++;this.confirmed++;return this.abort(id, "user_pin_operation_confirmed"); }
    if (flow.step === "user_pin_write_verify" && flow.scenario === "nested") { this.reads++;flow.heldWrite = true;return this.phone(id, flow, "preflight"); }
    if (!["user_pin_write_verify", "user_pin_write_resume"].includes(flow.step)) throw Error("Synthetic PIN step unavailable");
    this.writeAttempts++;return this.accept(id, flow);
  }
}
