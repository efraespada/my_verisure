import assert from "node:assert/strict";
import { test } from "node:test";
import { IncidentHistory, incidentHistoryScope } from "./incident-history.js";

const scope = "b".repeat(64);
const entry = { entry_id: "fixture", reason: null, incident_history_scope: scope };
const reference = "1b".repeat(16);
const photo = "4d".repeat(16);
const row = { date: 1790000000, open: false, reference };
const reply = { entry_id: "fixture", scope, incidents: [row, { date: null, open: null, reference: null }], omitted: 1 };
const timeline = { entry_id: "fixture", scope, reference, incidence_date: 1790000000, events: [
  { date: 1790000010, kind: "closed", photo_reference: null }, { date: null, kind: "camera_detection", photo_reference: photo },
] };
const gallery = { entry_id: "fixture", scope, reference, photo, images: [{ mime: "image/png", image: "YWJjZA==" }] };
const ok = result => ({ status: 200, ok: true, json: async () => result });

test("the roster is requested once for the exact entry and has a volatile lifetime", async () => {
  let now = 0, calls = 0;
  const model = new IncidentHistory(async (path, request) => {
    calls++;
    assert.equal(path, "/api/my_verisure/incident_history/fixture");
    assert.deepEqual(request, { method: "POST", headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" });
    return ok(reply);
  }, () => {}, () => now);
  assert.equal(incidentHistoryScope(entry), scope);
  assert.equal(incidentHistoryScope({ ...entry, reason: "inventory_unavailable" }), scope);
  await model.read({ ...entry, incident_history_scope: null });
  assert.equal(calls, 0);
  await model.read(entry);
  assert.deepEqual(model.state.rows, { incidents: reply.incidents, omitted: 1 });
  assert.notEqual(model.state.rows.incidents[0], reply.incidents[0]);
  now += 300000;
  model.reconcile(entry);
  assert.equal(model.state, null);
  assert.equal(calls, 1);
});

test("unknown values display explicitly and no arbitrary fields can enter the roster", async () => {
  for (const incidents of [null, Array(256).fill(row), [null], [{ ...row, number: "private" }],
    [{ ...row, date: "1790000000" }], [{ ...row, date: 0 }], [{ ...row, date: 253402300800 }],
    [{ ...row, open: "false" }], [{ ...row, reference: 10 }], [{ ...row, reference: "invalid" }], [row, { ...row }]]) {
    const model = new IncidentHistory(async () => ok({ ...reply, incidents }), () => {});
    await model.read(entry);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "incidents_unavailable");
  }
});

test("the selected detail issues one private request and follows the exact roster lifetime", async () => {
  let now = 0, calls = 0;
  const model = new IncidentHistory(async (path, request) => {
    calls++;
    if (path.endsWith("incident_history/fixture")) return ok(reply);
    assert.equal(path, "/api/my_verisure/incident_detail/fixture");
    assert.deepEqual(request, { method: "POST", headers: { "X-My-Verisure-Scope": scope, "X-My-Verisure-Incident": reference },
      cache: "no-store", redirect: "error" });
    return ok(timeline);
  }, () => {}, () => now);
  model.hideDetail();
  await model.readDetail(entry, reference);
  await model.read(entry);
  await model.readDetail(entry, null);
  await model.readDetail(entry, "0".repeat(32));
  assert.equal(calls, 1);
  await model.readDetail(entry, reference);
  assert.deepEqual(model.state.detail.value, { date: timeline.incidence_date, events: timeline.events });
  assert.notEqual(model.state.detail.value.events[0], timeline.events[0]);
  model.hideDetail();
  assert.equal(model.state.detail, null);
  assert.equal(calls, 2);
  now += 300000;
  await model.readDetail(entry, reference);
  assert.equal(model.state, null);
  assert.equal(calls, 2);
});

test("detail only admits exact receipt, recognized event shape and terminal results", async () => {
  for (const result of [null, { ...timeline, other: 1 }, { ...timeline, entry_id: "other" }, { ...timeline, scope: "other" },
    { ...timeline, reference: "0".repeat(32) }, { ...timeline, incidence_date: "private" }, { ...timeline, events: {} },
    { ...timeline, events: [] }, { ...timeline, events: Array(257).fill(timeline.events[0]) },
    { ...timeline, events: [{ ...timeline.events[0], label: "private" }] },
    { ...timeline, events: [{ ...timeline.events[0], date: -1 }] }, { ...timeline, events: [{ ...timeline.events[0], kind: "unknown" }] },
    { ...timeline, events: [{ ...timeline.events[0], photo_reference: "invalid" }] }]) {
    const model = new IncidentHistory(async path => ok(path.includes("/incident_history/") ? reply : result), () => {});
    await model.read(entry);
    await model.readDetail(entry, reference);
    assert.equal(model.state.detail.value, null);
    assert.equal(model.state.detail.error, "incident_detail_unavailable");
  }
  for (const [status, error] of [[404, "incident_detail_unavailable"], [409, "incidents_intervention"], [503, "incidents_paused"]]) {
    const model = new IncidentHistory(async path => path.includes("/incident_history/") ? ok(reply) : new Response(null, { status }), () => {});
    await model.read(entry);
    await model.readDetail(entry, reference);
    assert.equal(model.state.detail.error, error);
    assert.equal(model.state.detail.value, null);
  }
});

test("the selected photo set has one provider request, an exact envelope and a private lifetime", async () => {
  let requests = 0;
  const model = new IncidentHistory(async (path, request) => {
    requests++;
    if (path.includes("/incident_history/")) return ok(reply);
    if (path.includes("/incident_detail/")) return ok(timeline);
    assert.equal(path, "/api/my_verisure/incident_images/fixture");
    assert.deepEqual(request, { method: "POST", headers: {
      "X-My-Verisure-Scope": scope, "X-My-Verisure-Incident": reference, "X-My-Verisure-Photo": photo,
    }, cache: "no-store", redirect: "error" });
    return ok(gallery);
  }, () => {});
  model.hidePhotos();
  await model.readPhotos(entry, reference, photo);
  await model.read(entry);
  await model.readPhotos(entry, reference, photo);
  await model.readDetail(entry, reference);
  await model.readPhotos(entry, "0".repeat(32), photo);
  await model.readPhotos(entry, reference, "invalid");
  await model.readPhotos(entry, reference, "0".repeat(32));
  assert.equal(requests, 2);
  await model.readPhotos(entry, reference, photo);
  assert.equal(requests, 3);
  assert.deepEqual(model.state.detail.photos.value, ["data:image/png;base64,YWJjZA=="]);
  model.hidePhotos();
  assert.equal(model.state.detail.photos, null);
});

test("a gallery refuses foreign, oversized, malformed or active content", async () => {
  const image = gallery.images[0];
  for (const result of [null, { ...gallery, extra: "private" }, { ...gallery, reference: "foreign" },
    { ...gallery, photo: "foreign" }, { ...gallery, images: null }, { ...gallery, images: Array(9).fill(image) },
    { ...gallery, images: [{ ...image, id: "private" }] }, { ...gallery, images: [{ ...image, mime: "image/svg+xml" }] },
    { ...gallery, images: [{ ...image, image: 123 }] }, { ...gallery, images: [{ ...image, image: "a".repeat(2796240) }] },
    { ...gallery, images: [{ ...image, image: "abc" }] }, { ...gallery, images: [{ ...image, image: "http://x" }] }]) {
    const model = new IncidentHistory(async path => {
      if (path.includes("/incident_history/")) return ok(reply);
      if (path.includes("/incident_detail/")) return ok(timeline);
      return ok(result);
    }, () => {});
    await model.read(entry);
    await model.readDetail(entry, reference);
    await model.readPhotos(entry, reference, photo);
    assert.equal(model.state.detail.photos.value, null);
    assert.equal(model.state.detail.photos.error, "incident_photos_unavailable");
  }
});

test("pending gallery responses are discarded when closing the detail or photo set", async () => {
  for (const hide of ["photos", "detail"]) {
    let returned, queries = 0;
    const model = new IncidentHistory(async path => {
      if (path.includes("/incident_history/")) return ok(reply);
      if (path.includes("/incident_detail/")) return ok(timeline);
      queries++;
      return new Promise(resolve => { returned = resolve; });
    }, () => {});
    await model.read(entry);
    await model.readDetail(entry, reference);
    const pending = model.readPhotos(entry, reference, photo);
    await model.readPhotos(entry, reference, photo);
    if (hide === "photos") model.hidePhotos();
    else model.hideDetail();
    returned(ok(gallery));
    await pending;
    assert.equal(model.state.detail?.photos ?? null, null);
    assert.equal(queries, 1);
  }
});

test("annotated photos require the current grant and a separate explicit request", async () => {
  const granted = { ...entry, incident_photo_detections: true }, queries = [];
  const box = { kind: "person", left: 25, top: 20, width: 40, height: 50 };
  const secondBox = { ...box, kind: "pet", left: 15 };
  const images = [...gallery.images, { ...gallery.images[0], image: "YWJjZA==" }];
  const detections = { state: "reported", frames: [[box], [secondBox]] };
  const model = new IncidentHistory(async (path, request) => {
    if (path.includes("/incident_history/")) return ok(reply);
    if (path.includes("/incident_detail/")) return ok(timeline);
    queries.push(request.headers);
    return ok(request.headers["X-My-Verisure-Incident-Detections"] ? { ...gallery, images, detections } : gallery);
  }, () => {});
  await model.read(granted);
  await model.readDetail(granted, reference);
  await model.readPhotos(entry, reference, photo, true);
  assert.equal(queries.length, 0);
  await model.readPhotos(granted, reference, photo);
  assert.equal(model.state.detail.photos.detections, null);
  assert.equal(queries[0]["X-My-Verisure-Incident-Detections"], undefined);
  await model.readPhotos(granted, reference, photo, true);
  assert.deepEqual(model.state.detail.photos.detections, detections);
  assert.equal(queries[1]["X-My-Verisure-Incident-Detections"], "include");
  model.reconcile(entry);
  assert.equal(model.state.detail.photos, null);
});

test("an annotated response must align to the current gallery and can fall back to plain photos", async () => {
  const granted = { ...entry, incident_photo_detections: true };
  const box = { kind: "person", left: 25, top: 20, width: 40, height: 50 };
  for (const detections of [null, { state: "unknown", frames: [] }, { state: "reported", frames: null },
    { state: "empty", frames: [[box]] }, { state: "reported", frames: [] }, { state: "reported", frames: [[]] },
    { state: "reported", frames: [[{ ...box, width: 200 }]] }]) {
    const model = new IncidentHistory(async path => {
      if (path.includes("/incident_history/")) return ok(reply);
      if (path.includes("/incident_detail/")) return ok(timeline);
      return ok({ ...gallery, detections });
    }, () => {});
    await model.read(granted);
    await model.readDetail(granted, reference);
    await model.readPhotos(granted, reference, photo, true);
    assert.equal(model.state.detail.photos.error, "incident_photos_unavailable");
    assert.equal(model.state.detail.photos.value, null);
  }
  for (const state of ["empty", "unavailable", "verification", "paused"]) {
    const model = new IncidentHistory(async path => {
      if (path.includes("/incident_history/")) return ok(reply);
      if (path.includes("/incident_detail/")) return ok(timeline);
      return ok({ ...gallery, detections: { state, frames: [] } });
    }, () => {});
    await model.read(granted);
    await model.readDetail(granted, reference);
    await model.readPhotos(granted, reference, photo, true);
    assert.equal(model.state.detail.photos.detections.state, state);
    assert.deepEqual(model.state.detail.photos.value, ["data:image/png;base64,YWJjZA=="]);
  }
});

test("grant loss drops a pending annotated response before it can appear", async () => {
  const granted = { ...entry, incident_photo_detections: true };
  let release;
  const model = new IncidentHistory(async path => {
    if (path.includes("/incident_history/")) return ok(reply);
    if (path.includes("/incident_detail/")) return ok(timeline);
    return new Promise(resolve => { release = resolve; });
  }, () => {});
  await model.read(granted);
  await model.readDetail(granted, reference);
  const pending = model.readPhotos(granted, reference, photo, true);
  model.reconcile(entry);
  release(ok({ ...gallery, detections: { state: "empty", frames: [] } }));
  await pending;
  assert.equal(model.state.detail.photos, null);
});

test("late detail cannot appear after hiding, replacing or expiring the roster", async () => {
  for (const interrupt of ["hide", "replace", "expire", "revoke", "expire-during-json", "hide-during-json", "rejected-after-hide"]) {
    let now = 0, requests = 0;
    let completeRequest, rejectRequest, completeBody, bodyStarted;
    const readingBody = new Promise(resolve => { bodyStarted = resolve; });
    const model = new IncidentHistory(async path => {
      if (path.includes("/incident_history/")) return ok(reply);
      requests++;
      return new Promise((resolve, reject) => { completeRequest = resolve; rejectRequest = reject; });
    }, () => {}, () => now);
    await model.read(entry);
    const pending = model.readDetail(entry, reference);
    await model.readDetail(entry, reference);
    if (interrupt.endsWith("-during-json")) {
      completeRequest({ ok: true, json: () => {
        bodyStarted();
        return new Promise(resolve => { completeBody = resolve; });
      } });
      await readingBody;
      if (interrupt === "expire-during-json") now = 300000;
      else model.hideDetail();
      completeBody(timeline);
    } else {
      if (interrupt === "replace") await model.read(entry);
      if (interrupt === "revoke") model.reconcile(null);
      if (interrupt === "expire") now = 300000;
      if (interrupt === "hide" || interrupt === "rejected-after-hide") model.hideDetail();
      if (interrupt === "rejected-after-hide") rejectRequest(Error("late failure"));
      else completeRequest(ok(timeline));
    }
    await pending;
    assert.equal(model.state?.detail ?? null, null);
    assert.equal(requests, 1);
  }
});

test("a challenge and provider pause are explicit terminal results without replay", async () => {
  for (const [status, error] of [[409, "incidents_intervention"], [503, "incidents_paused"]]) {
    let calls = 0;
    const model = new IncidentHistory(async () => {
      calls++;
      return new Response(null, { status });
    }, () => {});
    await model.read(entry);
    assert.equal(calls, 1);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, error);
  }
});
