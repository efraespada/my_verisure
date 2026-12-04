import { test } from "node:test";
import assert from "node:assert/strict";
import { ActivityPhotoRead, activityPhotoTargets } from "./activity-photo.js";
import { historyModel } from "./history.js";

const instance = "a".repeat(32), reference = "f".repeat(64), scope = "e".repeat(64);
const target = { instance, reference, receipt: 7, expiresAt: 1200 };
const photo = { mime: "image/png", image: "AAAA" };
const response = (override = {}) => ({ entry_id: "one", scope, instance, reference, receipt: 7, picture: photo, ...override });

function fixture() {
  const items = [{ reference, title: "Synthetic", kind: 16, signal_type: 16, device_name: "Detector", actor: null, source: null,
    occurred_at: "2026-03-29 01:45:00", has_media: true, incident_reported: false }];
  const value = { items, offset: 0, limit: 30, more_possible: false, query: { offset: 0, limit: 30, signal_types: [0] },
    pages_read: [{ position: 0, observed_at: 1000, added: 1 }], capped: false };
  const activity = { state: "confirmed", value, observed_at: 1000, receipt: 7, next_cursor: null, last_confirmed: null,
    photos: [{ reference, expires_at: 1200 }] };
  return { entry_id: "one", reason: null, actions: ["list_activity"], activity_photo_scope: scope,
    history: { instance_id: instance, sources: { activity } } };
}

function selections(selected, now = 1000) {
  return activityPhotoTargets(selected, historyModel(selected, now), now);
}

test("only current authorized event references with a valid media lease yield selections", () => {
  const selected = fixture(), activity = selected.history.sources.activity;
  assert.deepEqual(selections(selected).get(reference), target);
  for (const invalid of [null, { ...selected, reason: "forbidden" }, { ...selected, activity_photo_scope: "" },
    { ...selected, history: undefined }, { ...selected, history: { ...selected.history, sources: undefined } },
    { ...selected, actions: [] }]) assert.equal(selections(invalid).size, 0);
  assert.equal(activityPhotoTargets(selected, { instance, sources: [] }, 1000).size, 0);
  assert.equal(activityPhotoTargets({ ...selected, history: undefined }, historyModel(selected, 1000), 1000).size, 0);
  assert.equal(activityPhotoTargets({ ...selected, history: { sources: {} } }, historyModel(selected, 1000), 1000).size, 0);
  assert.equal(activityPhotoTargets({ ...selected, history: {} }, historyModel(selected, 1000), 1000).size, 0);
  for (const photos of [null, Array(201).fill(activity.photos[0]), [null], [{ reference: 1, expires_at: 1200 }],
    [{ reference: "invalid", expires_at: 1200 }], [{ reference, expires_at: Infinity }], [{ reference, expires_at: 0 }],
    [activity.photos[0], activity.photos[0]], [{ reference: "c".repeat(64), expires_at: 1200 }],
    [{ reference, expires_at: 1301 }], [], [{ reference, expires_at: 1000 }]]) {
    const invalid = { ...selected, history: { instance_id: instance, sources: { activity: { ...activity, photos } } } };
    assert.equal(selections(invalid).size, 0);
  }
  assert.equal(selections(selected, 1200).size, 0);
  activity.value.items[0].has_media = false;
  assert.equal(selections(selected).size, 0);
});

test("the private read sends exactly the selected event and cancels in-flight results on change", async () => {
  const selected = fixture(), calls = [];
  let release, changes = 0, now = 1000;
  const reader = new ActivityPhotoRead((...args) => {
    calls.push(args);
    return new Promise(resolve => { release = resolve; });
  }, () => { changes++; }, () => 0, () => now);
  const model = historyModel(selected, now);
  assert.ok(new ActivityPhotoRead(() => {}, () => {}).wall() > 0);
  assert.equal(reader.visible(selected, model), null);
  for (const changed of [{ reference: "0".repeat(64) }, { instance: "b".repeat(32) }, { receipt: 6 }, { expiresAt: 1199 }]) {
    await reader.readSelection(selected, { ...target, ...changed });
  }
  assert.equal(calls.length, 0);
  const pending = reader.readSelection(selected, target);
  assert.equal(reader.visible(selected, model).pending, true);
  await reader.readSelection(selected, target);
  assert.deepEqual(calls, [["/api/my_verisure/activity_photo/one", { method: "POST", cache: "no-store", redirect: "error", headers: {
    "X-My-Verisure-Scope": scope, "X-My-Verisure-Activity-Event": reference, "X-My-Verisure-Activity-Instance": instance,
    "X-My-Verisure-Activity-Receipt": "7",
  } }]]);
  assert.equal(reader.visible(null, model), null);
  assert.equal(reader.visible({ ...selected, entry_id: "other" }, model), null);
  assert.equal(reader.visible({ ...selected, activity_photo_scope: "a".repeat(64) }, model), null);
  reader.reconcile(selected);
  release({ ok: true, json: async () => response() });
  await pending;
  assert.deepEqual(reader.visible(selected, model).rows, { image: "data:image/png;base64,AAAA", detections: null });
  assert.equal(changes, 2);
  const next = reader.readSelection(selected, target);
  selected.history.sources.activity.receipt++;
  reader.reconcile(selected);
  release({ ok: true, json: async () => response() });
  await next;
  assert.equal(reader.state, null);
  assert.equal(reader.visible(selected, model), null);
  selected.history.sources.activity.receipt = 7;
  const expires = reader.readSelection(selected, target);
  now = 1200;
  assert.equal(reader.visible(selected, model), null);
  reader.reconcile(selected);
  release({ ok: true, json: async () => response() });
  await expires;
  assert.equal(reader.state, null);
  reader.reconcile(selected);
});

test("the photo response must echo the selection and contain bounded static image data", async () => {
  const selected = fixture();
  for (const override of [{ instance: "b".repeat(32) }, { reference: "c".repeat(64) }, { receipt: 8 }, { picture: {} },
    { picture: { ...photo, mime: "image/svg+xml" } }, { picture: { ...photo, image: null } },
    { picture: { ...photo, image: "A".repeat(2800000) } }, { picture: { ...photo, image: "AAA" } },
    { picture: { ...photo, image: "AAA!" } }]) {
    const reader = new ActivityPhotoRead(async () => ({ ok: true, json: async () => response(override) }), () => {}, () => 0, () => 1000);
    await reader.readSelection(selected, target);
    assert.equal(reader.state.error, "activity_photo_unavailable");
    assert.equal(reader.state.rows, null);
  }
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    const reader = new ActivityPhotoRead(async () => ({ ok: false, status }), () => {}, () => 0, () => 1000);
    await reader.readSelection(selected, target);
    assert.equal(reader.state.error, `activity_photo_${error}`);
  }
});

test("detections need a current explicit grant and disappear on its revocation", async () => {
  const selected = fixture(), calls = [];
  const detection = { state: "reported", boxes: [{ kind: "person", left: 10, top: 20, width: 40, height: 50 }] };
  const reader = new ActivityPhotoRead(async (_path, options) => {
    calls.push(options.headers);
    return { ok: true, json: async () => response({ picture: { ...photo, detections: detection } }) };
  }, () => {}, () => 0, () => 1000);
  await reader.readSelection(selected, target, true);
  assert.equal(calls.length, 0);
  selected.activity_photo_detections = true;
  await reader.readSelection(selected, target, true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0]["X-My-Verisure-Activity-Detections"], "include");
  assert.deepEqual(reader.visible(selected, historyModel(selected, 1000)).rows.detections, detection);
  selected.activity_photo_detections = false;
  assert.equal(reader.visible(selected, historyModel(selected, 1000)), null);
  reader.reconcile(selected);
  assert.equal(reader.state, null);
});

test("overlay projection accepts only bounded geometry and preserves recoverable metadata states", async () => {
  const selected = { ...fixture(), activity_photo_detections: true };
  const box = { kind: "person", left: 0, top: 0, width: 100, height: 100 };
  for (const detection of [null, { state: "other", boxes: [] }, { state: "empty", boxes: null },
    { state: "reported", boxes: Array(33).fill(box) }, { state: "reported", boxes: [] }, { state: "empty", boxes: [box] },
    ...[null, { ...box, kind: "<literal>" }, { ...box, left: -1 }, { ...box, left: 101 }, { ...box, top: "0" },
      { ...box, width: 0 }, { ...box, height: 0 }, { ...box, left: 1 }, { ...box, top: 1 }].map(invalid => ({ state: "reported", boxes: [invalid] }))]) {
    const reader = new ActivityPhotoRead(async () => ({ ok: true, json: async () => response({ picture: { ...photo, detections: detection } }) }),
      () => {}, () => 0, () => 1000);
    await reader.readSelection(selected, target, true);
    assert.equal(reader.state.rows, null);
    assert.equal(reader.state.error, "activity_photo_unavailable");
  }
  for (const state of ["empty", "unavailable", "verification", "paused"]) {
    const picture = { ...photo, detections: { state, boxes: [] } };
    const reader = new ActivityPhotoRead(async () => ({ ok: true, json: async () => response({ picture }) }), () => {}, () => 0, () => 1000);
    await reader.readSelection(selected, target, true);
    assert.equal(reader.state.rows.detections.state, state);
    assert.equal(reader.state.rows.image, "data:image/png;base64,AAAA");
  }
});
