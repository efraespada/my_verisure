// Independent invented transport: never imported by the production panel.
const escaped = value => JSON.stringify(value).replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g, ch => "\\" + ch);
export class CodewordsFixture {
  constructor() {
    this.scenario = "standard";
    this.reads = 0; this.attempts = 0; this.accepted = 0; this.sends = 0; this.acks = 0;
    this.words = {
      "synthetic-one": { securitas: "<literal> https://example.invalid/", customer: "BRAVO", coercion: null },
      "synthetic-two": { securitas: "ECHO", customer: "FOXTROT", coercion: "GOLF" },
    };
  }
  result(id, flow, step, schema = [], placeholders) {
    flow.step = step;
    return { type: "form", handler: "my_verisure", flow_id: id, step_id: step,
      errors: {}, data_schema: schema, ...(placeholders ? { description_placeholders: placeholders } : {}) };
  }
  abort(id, reason) { return { type: "abort", handler: "my_verisure", flow_id: id, reason }; }
  phone(id, flow, phase) {
    return this.result(id, flow, `codewords_${phase}_phone`, [{ name: "phone_id", selector: { select: {
      options: [{ value: "0", label: "••••08" }, { value: "1", label: "••••19" }],
    } } }]);
  }
  code(id, flow, phase) {
    return this.result(id, flow, phase === "write_resume" ? "codewords_write_resume" : `codewords_${phase}_verify`,
      [{ name: "otp_code", selector: { text: { type: "password" } } }]);
  }
  initial(id, flow) {
    if (flow.mode === "read") return this.result(id, flow, "codewords_view", [],
      Object.fromEntries(Object.entries(this.words[flow.entryId]).map(([key, value]) => [key, value === null ? "—" : escaped(value)])));
    return this.result(id, flow, "codewords_change", [
      { name: "word_kind", selector: { select: { options: ["securitas", "customer", "coercion"] } } },
      ...["word_value", "word_repeat"].map(name => ({ name, selector: { text: { type: "password" } } })),
      { name: "word_confirm", type: "boolean" },
    ]);
  }
  write(id, flow) {
    this.attempts++;
    if (flow.scenario !== "no_sms") return this.phone(id, flow, "write");
    return this.accept(id, flow);
  }
  accept(id, flow) {
    this.accepted++;
    this.words[flow.entryId][flow.kind] = flow.value;
    delete flow.value;
    this.reads++;
    if (flow.scenario === "readback_failure") return this.abort(id, "codewords_readback_unconfirmed");
    if (["standard", "all_sms", "nested"].includes(flow.scenario)) return this.phone(id, flow, "readback");
    return this.abort(id, "codewords_verified");
  }
  step(id, flow, values) {
    if (flow.step === "codewords") {
      if (!["codewords_read", "codewords_change"].includes(values.next_step_id)) throw Error("Synthetic mode unavailable");
      flow.mode = values.next_step_id.slice(10); flow.scenario = this.scenario;
      flow.deadline = performance.now() + 300000; this.reads++;
      return ["read_sms", "all_sms"].includes(flow.scenario) ? this.phone(id, flow, "read") : this.initial(id, flow);
    }
    if (performance.now() >= flow.deadline) return this.abort(id, "codewords_expired");
    if (flow.step === "codewords_view") return this.abort(id, "codewords_closed");
    if (flow.step === "codewords_change") {
      if (!["securitas", "customer", "coercion"].includes(values.word_kind) || !/^[A-Za-z]{2,20}$/.test(values.word_value)
        || values.word_repeat !== values.word_value || values.word_confirm !== true) throw Error("Synthetic input invalid");
      flow.kind = values.word_kind; flow.value = values.word_value.toUpperCase(); this.reads++;
      if (flow.scenario === "conflict") return this.abort(id, "codewords_conflict");
      if (this.words[flow.entryId][flow.kind] === flow.value) return this.abort(id, "codewords_verified");
      return flow.scenario === "all_sms" ? this.phone(id, flow, "preflight") : this.write(id, flow);
    }
    if (flow.step.endsWith("_phone")) {
      if (!["0", "1"].includes(values.phone_id)) throw Error("Synthetic phone unavailable");
      this.sends++;
      if (flow.scenario === "send_failure") return this.abort(id, "codewords_unconfirmed");
      this.acks++;
      return this.code(id, flow, flow.step.split("_")[1]);
    }
    if (!/^[0-9]{6,8}$/.test(values.otp_code)) throw Error("Synthetic code invalid");
    if (flow.step === "codewords_read_verify") return this.initial(id, flow);
    if (flow.step === "codewords_readback_verify") return this.abort(id, "codewords_verified");
    if (flow.step === "codewords_preflight_verify") return flow.heldWrite ? this.code(id, flow, "write_resume") : this.write(id, flow);
    if (flow.step === "codewords_write_verify") {
      this.reads++;
      if (flow.scenario === "nested") { flow.heldWrite = true; return this.phone(id, flow, "preflight"); }
    }
    if (!["codewords_write_verify", "codewords_write_resume"].includes(flow.step)) throw Error("Synthetic step unavailable");
    return this.accept(id, flow);
  }
}
