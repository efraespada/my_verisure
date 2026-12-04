import { test } from "node:test";
import assert from "node:assert/strict";
import { PanelController } from "./controller.js";
import { REMOTE_REVISION_ACTION, fetchRemoteRevisionReport, remoteRevisionAllowed, remoteRevisionConfirmed, remoteRevisionModel, remoteRevisionReport } from "./remote-revision.js";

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

const reportRef = "a".repeat(32);
const reportSelected = () => ({ ...make(), remote_revision_report_ref: reportRef });
const pdf = () => new Response("synthetic report", { headers: { "Content-Type": "application/pdf" } });

test("the panel requires a current valid report receipt and uses one authenticated binary request", async () => {
  for (const selected of [null, make(null), { ...reportSelected(), entry_id: false }, { ...reportSelected(), entry_id: "../other" },
    make(), { ...reportSelected(), remote_revision_report_ref: "forged" }]) assert.equal(remoteRevisionReport(selected, 1000), null);
  assert.equal(remoteRevisionReport(reportSelected(), 1300), null);
  const intent = remoteRevisionReport(reportSelected(), 1000);
  const result = await fetchRemoteRevisionReport(intent, async (path, options) => {
    assert.equal(path, "/api/my_verisure/remote_revision_report/one");
    assert.deepEqual(options, { method: "POST", headers: { "X-My-Verisure-Observation": reportRef }, cache: "no-store", redirect: "error" });
    return pdf();
  });
  assert.equal(result.filename, "my-verisure-remote-inspection-2028-02-29.pdf");
  assert.equal(await result.blob.text(), "synthetic report");
});

test("only bounded PDF responses can download and provider challenge or pause has its own notice", async () => {
  const intent = remoteRevisionReport(reportSelected(), 1000);
  const outcome = status => fetchRemoteRevisionReport(intent, async () => new Response(null, { status }));
  assert.deepEqual(await outcome(409), { notice: "report_intervention" });
  assert.deepEqual(await outcome(503), { notice: "report_paused" });
  await assert.rejects(outcome(404));
  await assert.rejects(fetchRemoteRevisionReport(intent, async () => new Response("endpoint error")));
  for (const size of [0, 8 * 1024 * 1024 + 1]) {
    const body = new Uint8Array(size);
    await assert.rejects(fetchRemoteRevisionReport(intent, async () => new Response(body, { headers: { "Content-Type": "application/pdf" } })));
  }
});

test("controller publishes a download or a private failure only for the current route", async () => {
  const controller = new PanelController(async () => ({ entries: [], selected: reportSelected() }), () => {}, () => 0, () => 1000);
  let fetches = 0, downloads = 0;
  const fetcher = async () => { fetches++; return pdf(); };
  const save = (_blob, name) => { downloads++; assert.equal(name, "my-verisure-remote-inspection-2028-02-29.pdf"); };
  const current = () => true;
  await controller.downloadRemoteRevision(fetcher, save, current);
  assert.equal(fetches, 0);
  await controller.select("one");
  controller.state.loading = true;
  await controller.downloadRemoteRevision(fetcher, save, current);
  controller.state.loading = false;
  assert.equal(fetches, 0);
  const ready = controller.downloadRemoteRevision(fetcher, save, current);
  await controller.downloadRemoteRevision(fetcher, save, current);
  await ready;
  assert.equal(fetches, 1);
  assert.equal(downloads, 1);
  assert.equal(controller.state.notice, "report_downloaded");
  await controller.downloadRemoteRevision(async () => new Response(null, { status: 409 }), save, current);
  assert.equal(controller.state.notice, "report_intervention");
  await controller.downloadRemoteRevision(async () => { throw Error("invented failure"); }, save, current);
  assert.equal(controller.state.error, "report_unavailable");
  await controller.downloadRemoteRevision(async () => { throw Error("invented failure"); }, save, () => false);
  assert.equal(controller.state.error, "");
  await controller.downloadRemoteRevision(fetcher, save, () => false);
  assert.equal(controller.state.notice, "");
  assert.equal(downloads, 1);
  await controller.downloadRemoteRevision(async () => {
    controller.state.selected.remote_revision_report_ref = "b".repeat(32);
    return pdf();
  }, save, current);
  assert.equal(downloads, 1);
  await controller.downloadRemoteRevision(async () => { controller.dispose(); return pdf(); }, save, current);
  await controller.downloadRemoteRevision(fetcher, save, current);
  assert.equal(downloads, 1);
});
