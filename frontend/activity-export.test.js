import assert from "node:assert/strict";
import { test } from "node:test";
import { ActivityExport, activityExportSelection } from "./activity-export.js";

const scope = "e".repeat(64), instance = "f".repeat(32);
const selected = { entry_id: "fixture", reason: null, activity_export_scope: scope };
const activity = { source: "activity", observation: { current: { receipt: 2, value: { items: [{}] } } } };
const model = { instance, sources: [activity] };
const selection = activityExportSelection(selected, model);
const content = '"Date";"Alias";"Device";"User";"Source"\r\n';
const csv = body => new Response(body, { headers: { "Content-Type": "text/csv; charset=utf-8" } });

test("selection requires a current non-empty activity page with the scoped receipt", () => {
  assert.deepEqual(selection, { entry: "fixture", scope, instance, receipt: 2 });
  assert.equal(activityExportSelection({ ...selected, reason: "stale" }, model), null);
  assert.equal(activityExportSelection({ ...selected, activity_export_scope: null }, model), null);
  assert.equal(activityExportSelection(selected, { ...model, sources: [] }), null);
  assert.equal(activityExportSelection(selected, { ...model, instance: "bad" }), null);
  for (const current of [null, { receipt: -1, value: { items: [{}] } },
    { receipt: "1", value: { items: [{}] } }, { receipt: 2, value: { items: [] } }]) {
    assert.equal(activityExportSelection(selected, { ...model, sources: [{ ...activity, observation: { current } }] }), null);
  }
});

test("download sends the exact receipt and saves once for the current browser", async () => {
  const calls = [], saves = [];
  let resolve;
  const flow = new ActivityExport((...args) => { calls.push(args); return new Promise(done => { resolve = done; }); }, () => {});
  const save = (...args) => saves.push(args);
  flow.clear();
  await flow.download(null, () => true, save);
  await flow.download(selection, () => false, save);
  assert.deepEqual(calls, []);
  const pending = flow.download(selection, () => true, save);
  await flow.download(selection, () => true, save);
  assert.equal(flow.state.pending, true);
  resolve(csv(content));
  await pending;
  assert.deepEqual(calls, [["/api/my_verisure/activity_export/fixture", {
    method: "POST", cache: "no-store", redirect: "error", headers: {
      "X-My-Verisure-Scope": scope, "X-My-Verisure-Activity-Instance": instance, "X-My-Verisure-Activity-Receipt": "2",
    },
  }]]);
  assert.equal(saves.length, 1);
  assert.equal(await saves[0][0].text(), content);
  assert.equal(saves[0][1], "my-verisure-activity.csv");
  assert.equal(flow.state.downloaded, true);
  assert.equal(flow.state.pending, false);
  for (const changed of [{ entry: "other" }, { scope: "b" }, { instance: "c" }, { receipt: 3 }]) {
    const later = new ActivityExport(async () => csv(content), () => {});
    await later.download(selection, () => true, save);
    later.reconcile({ ...selection, ...changed });
    assert.equal(later.state, null);
  }
});

test("failures publish a bounded status without triggering a download or a second call", async () => {
  for (const [response, error] of [
    [new Response(null, { status: 409 }), "verification"], [new Response(null, { status: 503 }), "paused"],
    [new Response(null, { status: 404 }), "unavailable"], [new Response(content), "unavailable"],
    [csv(""), "unavailable"], [csv("x".repeat(1024 * 1024 + 1)), "unavailable"],
  ]) {
    let packets = 0;
    const flow = new ActivityExport(async () => { packets++; return response; }, () => {});
    await flow.download(selection, () => true, () => assert.fail("unexpected save"));
    assert.equal(flow.state.error, `activity_export_${error}`);
    assert.equal(packets, 1);
  }
});

test("a superseded or expired selection discards late attachment bytes and errors", async () => {
  let resolve, current = true;
  const flow = new ActivityExport(() => new Promise(done => { resolve = done; }), () => {});
  const save = () => assert.fail("stale download");
  const pending = flow.download(selection, () => current, save);
  flow.reconcile(null);
  resolve(csv(content));
  await pending;
  assert.equal(flow.state, null);

  const later = new ActivityExport(async () => ({
    ok: true, headers: new Headers({ "Content-Type": "text/csv; charset=utf-8" }),
    async blob() { current = false; return new Blob([content]); },
  }), () => {});
  await later.download(selection, () => current, save);
  assert.equal(later.state, null);
  const interrupted = new ActivityExport(async () => { current = false; throw Error("cancelled"); }, () => {});
  current = true;
  await interrupted.download(selection, () => current, save);
  assert.equal(interrupted.state, null);
});
