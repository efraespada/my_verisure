import { test } from "node:test";
import assert from "node:assert/strict";
import { PanelController } from "./controller.js";
import { REMOTE_REVISION_ACTION, remoteRevisionAllowed, remoteRevisionConfirmed, remoteRevisionModel } from "./remote-revision.js";

const make = (date = "2028-02-29", observed_at = 1000) => ({ entry_id: "one", reason: null,
  actions: [REMOTE_REVISION_ACTION], last_remote_revision: { date, observed_at, state: "confirmed" } });

test("the reported date differs from receipt time and an explicit empty date", () => {
  for (const date of ["2028-02-29", null]) {
    const selected = make(date);
    assert.deepEqual(remoteRevisionModel(selected, 1000), { state: "confirmed", date, observedAt: 1000 });
    assert(remoteRevisionConfirmed(selected, { date, observed_at: 1000 }, 1000));
    assert(!remoteRevisionConfirmed(selected, { date, observed_at: 1001 }, 1000));
    assert(!remoteRevisionConfirmed(selected, { date: "2026-03-01", observed_at: 1000 }, 1000));
  }
  for (const date of ["2026-02-29", "2026-02-30", "0000-01-01", "2026-2-01", "2026-99-99", 20260101, "2026-01-01T10:00:00"]) {
    assert.equal(remoteRevisionModel(make(date), 1000).date, null);
    assert.equal(remoteRevisionModel(make(date), 1000).state, "unknown");
  }
  const selected = make();
  for (const receipt of [-1, "1000", 1061]) assert.equal(remoteRevisionModel(make(null, receipt), 1000).state, "stale");
  assert.equal(remoteRevisionModel(selected, -1).state, "stale");
  assert.equal(remoteRevisionModel(selected, 1299.999).state, "confirmed");
  assert.equal(remoteRevisionModel(selected, 1300).state, "stale");
  assert(!remoteRevisionConfirmed(selected, { date: selected.last_remote_revision.date, observed_at: 1000 }, 1300));
  assert(!remoteRevisionConfirmed(selected, null, 1000));
  assert(!remoteRevisionConfirmed(selected, { date: null, observed_at: 1000, report: "private" }, 1000));
});

test("revoked scopes and malformed observations only render unknown", () => {
  for (const selected of [null, { reason: null }, { ...make(), actions: [] }, { ...make(), reason: "disabled" }]) {
    assert(!remoteRevisionAllowed(selected));
    assert.equal(remoteRevisionModel(selected, 1000).state, "unknown");
  }
  const selected = make();
  selected.last_remote_revision.report = "private";
  assert.equal(remoteRevisionModel(selected, 1000).state, "unknown");
  delete selected.last_remote_revision.report;
  for (const state of ["pending", "unconfirmed", "stale", "unknown", "untrusted"]) {
    selected.last_remote_revision.state = state;
    assert.equal(remoteRevisionModel(selected, 1000).state, state === "untrusted" ? "unknown" : state);
    assert.equal(remoteRevisionModel(selected, 1000).date, null);
  }
});

test("only one explicit request is sent before reconciling the exact catalog receipt", async () => {
  for (const result of [{ date: null, observed_at: 1000 }, { date: null, observed_at: 999 }, { outcome: "intervention_required" }]) {
    const selected = make(null), calls = [];
    const controller = new PanelController(async request => {
      calls.push(request);
      return request.type === "call_service" ? { response: result } : { entries: [{ entry_id: "one" }], selected };
    }, () => {}, () => 0, () => 1000);
    await controller.select("one");
    await controller.readRemoteRevision();
    assert.deepEqual(calls.map(x => x.type), ["my_verisure/management/catalog", "call_service", "my_verisure/management/catalog"]);
    assert.deepEqual(calls[1], { type: "call_service", domain: "my_verisure", service: REMOTE_REVISION_ACTION,
      service_data: { config_entry_id: "one" }, return_response: true });
    if (result.outcome) assert.equal(controller.state.notice, "intervention_required");
    else if (result.observed_at === 999) assert.equal(controller.state.error, "unconfirmed");
    else assert.equal(controller.state.notice, "remote_revision_received");
  }
});
