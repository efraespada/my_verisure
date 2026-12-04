import { test } from "node:test";
import assert from "node:assert/strict";
import { contactModel, contactReadConfirmed, contactsAllowed } from "./contact-states.js";
import { PanelController } from "./controller.js";

const first = "physical_" + "a".repeat(64), second = "physical_" + "b".repeat(64);
const make = () => ({ entry_id: "one", reason: null, actions: ["get_contact_states"],
  contact_states: { state: "confirmed", observed_at: 1000, contacts: {
    [first]: { open: true, reported_at: "reported <date>" }, [second]: { open: false, reported_at: 0 },
  } }, devices: [{ reference: first, alias: "Contacto <literal>" }, { reference: second, alias: null }] });

test("the model keeps literal reports and distinct receipt time", () => {
  const selected = make();
  assert.deepEqual(contactModel(selected, 1000), { state: "confirmed", observedAt: 1000, rows: [
    { reference: first, alias: "Contacto <literal>", open: true, reportedAt: "reported <date>" },
    { reference: second, alias: null, open: false, reportedAt: 0 },
  ] });
  selected.devices.push(null, { reference: 7 }, { reference: first }, { reference: "physical_" + "c".repeat(64) });
  assert.equal(contactModel(selected, 1000).rows.length, 2);
  for (const received of [0, NaN, -1, "1000", 1061]) {
    selected.contact_states.observed_at = received;
    assert.equal(contactModel(selected, 1000).rows[0].open, null);
  }
  selected.contact_states.observed_at = 1000;
  assert.equal(contactModel(selected, 1299.999).rows[0].open, true);
  assert.equal(contactModel(selected, 1300).state, "stale");
  assert.equal(contactModel(selected, -1).state, "stale");
  selected.contact_states.state = "unexpected";
  assert.equal(contactModel(selected, 1000).state, "unknown");
  assert.equal(contactModel(selected, 1000).rows[0].reportedAt, null);
});

test("invalid scope, identity or transport metadata cannot be displayed as a contact state", () => {
  for (const selected of [null, { reason: "stale" }, { reason: null }, { reason: null, actions: [] }]) {
    assert(!contactsAllowed(selected));
    assert.deepEqual(contactModel(selected, 1000).rows, []);
  }
  const minimal = { reason: null, actions: ["get_contact_states"] };
  assert.equal(contactModel(minimal, 1000).state, "unknown");
  assert.deepEqual(contactModel({ ...minimal, devices: [{ reference: first }] }, 1000).rows, []);
  for (const reading of [null, [], { open: false }, { open: "closed", reported_at: null },
    { open: null, reported_at: 2026 }, { open: true, reported_at: " " }, { open: true, reported_at: "x".repeat(65) },
    { open: true, reported_at: "a\n" }, { open: true, reported_at: -1 }, { open: true, reported_at: {} },
    { open: null, reported_at: null }, { open: false, reported_at: null, zone: "hidden" }]) {
    const selected = make();
    selected.contact_states.contacts[first] = reading;
    assert.equal(contactModel(selected, 1000).rows[0].open, null);
  }
  const selected = make(), original = { contacts: selected.contact_states.contacts, observed_at: 1000 };
  assert(contactReadConfirmed(selected, original, 1000));
  assert(!contactReadConfirmed(selected, null, 1000));
  assert(!contactReadConfirmed(selected, { contacts: [], observed_at: 1000 }, 1000));
  assert(!contactReadConfirmed(selected, { ...original, observed_at: 900 }, 1000));
  assert(!contactReadConfirmed(selected, original, 1300));
  for (const contacts of [{}, { ...original.contacts, [first]: null }, { ...original.contacts, [first]: { open: false, reported_at: "reported <date>" } },
    { ...original.contacts, [first]: { open: true, reported_at: "different" } }]) {
    assert(!contactReadConfirmed(selected, { ...original, contacts }, 1000));
  }
  selected.contact_states.contacts[first] = {open: 0, reported_at: null};
  assert(!contactReadConfirmed(selected, { ...original, contacts: { ...original.contacts, [first]: {open: true, reported_at: null} } }, 1000));
  selected.contact_states.contacts = {};
  assert(!contactReadConfirmed(selected, { ...original, contacts: {} }, 1000));
  selected.contact_states.contacts = null;
  assert(!contactReadConfirmed(selected, original, 1000));
  const invalid = { invalid: {open: true, reported_at: null} };
  selected.contact_states.contacts = invalid;
  assert(!contactReadConfirmed(selected, { ...original, contacts: invalid }, 1000));
  const oversized = Object.fromEntries(Array.from({ length: 513 }, (_, i) => [String(i), invalid.invalid]));
  selected.contact_states.contacts = oversized;
  assert(!contactReadConfirmed(selected, { ...original, contacts: oversized }, 1000));
});

test("one explicit read reconciles through a local catalog without retrying", async () => {
  for (const mode of ["ok", "failure", "revoked", "challenge", "wrong_entry", "dispose_during_call", "dispose_during_catalog"]) {
    const selected = make(), calls = [];
    let controller;
    const send = async request => {
      calls.push(request);
      if (request.type === "my_verisure/management/catalog") {
        if (calls.length > 1 && mode === "revoked") selected.actions = [];
        if (calls.length > 1 && mode === "dispose_during_catalog") controller.dispose();
        return structuredClone({ entries: [{ entry_id: "one" }], selected });
      }
      if (mode === "failure") throw Error("Private provider failure");
      if (mode === "dispose_during_call") controller.dispose();
      if (mode === "wrong_entry") controller.selection = "other";
      if (mode === "challenge" || mode === "revoked") return { response: { outcome: "intervention_required" } };
      return { response: { contacts: selected.contact_states.contacts, observed_at: selected.contact_states.observed_at } };
    };
    controller = new PanelController(send, () => {}, () => 0, () => 1000);
    await controller.readContacts();
    assert.equal(controller.state.error, "control_unavailable");
    await controller.select("one");
    controller.state.loading = true;
    await controller.readContacts();
    controller.state.loading = false;
    controller.state.busy = true;
    await controller.readContacts();
    controller.state.busy = false;
    await controller.readContacts();
    const service = calls.filter(item => item.type === "call_service");
    assert.deepEqual(service, [{ type: "call_service", domain: "my_verisure", service: "get_contact_states",
      service_data: { config_entry_id: "one" }, return_response: true }]);
    if (mode === "ok") assert.equal(controller.state.notice, "contacts_read_confirmed");
    else if (mode === "challenge") assert.equal(controller.state.notice, "intervention_required");
    else if (mode.startsWith("dispose")) assert.equal(controller.active, false);
    else assert.equal(controller.state.error, "unconfirmed");
    controller.dispose();
    await controller.readContacts();
    assert.equal(calls.filter(item => item.type === "call_service").length, 1);
  }
});
