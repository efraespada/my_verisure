import assert from "node:assert/strict";
import { test } from "node:test";
import { IncidentHistory, incidentHistoryScope } from "./incident-history.js";
import { incidentEventText, incidentKinds } from "./incident-events.js";
import { incidentSummaryText } from "./incident-summary.js";

const scope = "b".repeat(64);
const entry = { entry_id: "fixture", reason: null, incident_history_scope: scope };
const reference = "1b".repeat(16);
const photo = "4d".repeat(16);
const report = "8e".repeat(16);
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
    { ...timeline, events: [{ ...timeline.events[0], photo_reference: "invalid" }] }, { ...timeline, events: [null] },
    { ...timeline, report_reference: null }, { ...timeline, report_reference: "private" }]) {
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

test("the authorized detail preserves bounded non-identifying context and labels it in both languages", async () => {
  const photographed = { date: 1790000010, kind: "intrusion_signal", photo_reference: photo,
    context: { device_family: "photo_detector", entry_delay: true } };
  const events = [photographed, { date: null, kind: "disarmed", photo_reference: null,
    context: { credential: "pin", interface: "keypad" } },
  { date: null, kind: "contact_round", photo_reference: null, context: { contact_position: 3 } },
  { date: null, kind: "verification", photo_reference: null, context: { verification_method: "landline" } },
  { date: null, kind: "confirmed_intrusion", photo_reference: null }];
  const model = new IncidentHistory(async path => ok(path.includes("/incident_history/") ? reply : { ...timeline, events }), () => {});
  await model.read(entry);
  await model.readDetail(entry, reference);
  const selected = model.state.detail.value.events;
  assert.deepEqual(selected, events);
  assert.notEqual(selected[0].context, photographed.context);
  assert.deepEqual(selected.map(event => incidentEventText(event, "es-ES")), [
    "Señal de intrusión · Fotodetector · Retardo de entrada", "Sistema desconectado · Usó un PIN · Desde un teclado",
    "Ronda de contactos · Contacto 3", "Verificación · Llamada al teléfono fijo", "Intrusión confirmada",
  ]);
  assert.equal(incidentEventText(selected[0], "en"), "Intrusion signal · Photo detector · Entry delay");
  assert.equal(incidentEventText(selected[2]), "Contact round · Contact 3");
  for (const kind of incidentKinds) {
    assert.ok(incidentEventText({ kind }, "en") && incidentEventText({ kind }, "es"));
  }
});

test("event context is exact, typed, and specific to the event kind", async () => {
  const entries = [
    ["disarmed", {}], ["disarmed", null], ["disarmed", []], ["disarmed", { credential: "private-name" }],
    ["disarmed", { interface: true }], ["disarmed", { userName: "private" }],
    ["disarmed", JSON.parse('{"__proto__":{"credential":"pin"}}')],
    ["closed", { interface: "keypad" }], ["intrusion_signal", { entry_delay: false }],
    ["intrusion_signal", { device_family: "YR09" }], ["disarmed", { device_family: "photo_detector" }],
    ...[0, 7, 2.5, "3", true].map(contact_position => ["contact_round", { contact_position }]),
    ["verification", { verification_method: "private" }], ["verification", { verification_method: "constructor" }],
  ];
  for (const [kind, context] of entries) {
    const events = [{ ...timeline.events[0], kind, context }];
    const model = new IncidentHistory(async path => ok(path.includes("/incident_history/") ? reply : { ...timeline, events }), () => {});
    await model.read(entry);
    await model.readDetail(entry, reference);
    assert.equal(model.state.detail.value, null);
    assert.equal(model.state.detail.error, "incident_detail_unavailable");
  }
});

const summaryDetail = (summary, confirmed) => ({
  ...timeline, summary, events: confirmed ? [
    ...timeline.events, { date: 1790000000, kind: "confirmed_intrusion", photo_reference: null },
  ] : timeline.events,
});

test("the detail reports a closed case and earlier intrusion independently of the roster", async () => {
  const summary = { stage: "closed_without_contact", intrusion_confirmed: true, contact_feedback: "opening" };
  const reads = [];
  const model = new IncidentHistory(async path => {
    reads.push(path);
    return ok(path.includes("/incident_history/") ? reply : summaryDetail(summary, true));
  }, () => {});
  await model.read(entry);
  assert.equal(model.state.rows.incidents[0].open, false);
  assert.equal(reads.length, 1);
  await model.readDetail(entry, reference);
  const projected = model.state.detail.value.summary;
  assert.deepEqual(projected, summary);
  assert.notEqual(projected, summary);
  assert.equal(reads.length, 2);
  assert.equal(incidentSummaryText(projected, "es-ES"),
    "Cerrada tras una ronda sin respuesta · Intrusión confirmada por Verisure · Apertura de una puerta o ventana comunicada");
  assert.equal(incidentSummaryText(projected, "en"),
    "Closed after an unanswered contact round · Intrusion confirmed by Verisure · Open door or window reported");
  assert.equal(incidentSummaryText({ stage: "intrusion_confirmed", intrusion_confirmed: true }), "Intrusion confirmed by Verisure");
  assert.equal(incidentSummaryText({ stage: "unreported", intrusion_confirmed: false }, "es"), "Sin resultado informado en el detalle");
  model.hideDetail();
  assert.equal(model.state.detail, null);
});

test("the incident summary admits only bounded consistent stages and contact feedback", async () => {
  const closed = { stage: "closed", intrusion_confirmed: false };
  const contactVerification = { stage: "contact_feedback_verification", intrusion_confirmed: false };
  const closedWithoutContact = { stage: "closed_without_contact", intrusion_confirmed: false };
  const fixtures = [
    [closed, false, true], [{ ...closed, stage: "unreported" }, false, true],
    [{ ...closed, stage: "responder_verification" }, false, true],
    [{ stage: "intrusion_confirmed", intrusion_confirmed: true }, true, true],
    [closedWithoutContact, false, true],
    [{ ...contactVerification, contact_feedback: "authorized_person" }, false, true],
    [{ ...closedWithoutContact, contact_feedback: "animal" }, false, true],
    [null, false, false], [{}, false, false], [{ ...closed, stage: ["closed"] }, false, false],
    [{ ...closed, stage: "constructor" }, false, false], [{ ...closed, intrusion_confirmed: 0 }, false, false],
    [{ ...closed, stage: "intrusion_confirmed" }, false, false],
    [{ stage: "unreported", intrusion_confirmed: true }, true, false],
    [{ ...closed, intrusion_confirmed: true }, false, false], [closed, true, false],
    [contactVerification, false, false], [{ ...closed, raw: "private" }, false, false],
    [{ ...closed, contact_feedback: "opening" }, false, false],
    [{ ...closedWithoutContact, contact_feedback: {} }, false, false],
    [{ ...closedWithoutContact, contact_feedback: "private" }, false, false],
    [{ ...closedWithoutContact, contact_feedback: "opening", contactName: "private" }, false, false],
  ];
  for (const [summary, confirmed, valid] of fixtures) {
    const model = new IncidentHistory(async path => ok(path.includes("/incident_history/")
      ? reply : summaryDetail(summary, confirmed)), () => {});
    await model.read(entry);
    await model.readDetail(entry, reference);
    assert.equal(model.state.detail.error, valid ? "" : "incident_detail_unavailable");
    assert.deepEqual(model.state.detail.value?.summary, valid ? summary : undefined);
  }
});

const pdf = () => new Response(new Blob(["%PDF-1.6\n%%EOF"], { type: "application/pdf" }),
  { headers: { "Content-Type": "application/pdf" } });

async function openedReport(respond, now, hasReport = true) {
  const requests = [];
  const model = new IncidentHistory(async (path, request) => {
    requests.push(path);
    if (path.includes("/incident_history/")) return ok(reply);
    if (path.includes("/incident_detail/")) return ok(hasReport ? { ...timeline, report_reference: report } : timeline);
    assert.equal(path, "/api/my_verisure/incident_occupancy_report/fixture");
    assert.deepEqual(request, { method: "POST", headers: { "X-My-Verisure-Scope": scope,
      "X-My-Verisure-Incident": reference, "X-My-Verisure-Incident-Report": report },
      cache: "no-store", redirect: "error" });
    return respond();
  }, () => {}, now);
  await model.read(entry);
  await model.readDetail(entry, reference);
  return { model, requests };
}

test("the displayed report sends one private request on click and downloads an exact PDF filename", async () => {
  let release;
  const { model, requests } = await openedReport(() => new Promise(resolve => { release = resolve; }));
  assert.equal(requests.length, 2);
  const saves = [];
  const save = (...args) => saves.push(args);
  const active = () => true;
  await model.downloadOccupancyReport(entry, reference, "invalid", active, save);
  await model.downloadOccupancyReport(entry, report, report, active, save);
  await model.downloadOccupancyReport(entry, reference, photo, active, save);
  await model.downloadOccupancyReport(entry, reference, report, () => false, save);
  assert.equal(requests.length, 2);
  const pending = model.downloadOccupancyReport(entry, reference, report, active, save);
  assert.equal(model.state.detail.report.pending, true);
  await model.downloadOccupancyReport(entry, reference, report, active, save);
  assert.equal(requests.length, 3);
  release(pdf());
  await pending;
  assert.deepEqual(model.state.detail.report, { pending: false, value: true, error: "" });
  const [[content, filename]] = saves;
  assert.equal(await content.text(), "%PDF-1.6\n%%EOF");
  assert.equal(filename, "my-verisure-occupancy-report.pdf");
  model.hideDetail();
  await model.downloadOccupancyReport(entry, reference, report, active, save);
  const unavailable = await openedReport(pdf, undefined, false);
  await unavailable.model.downloadOccupancyReport(entry, reference, report, active, save);
  assert.equal(unavailable.requests.length, 2);
  assert.equal(requests.length, 3);
});

test("a failed report is recoverable on deliberate retry without saving invalid content", async () => {
  const unavailable = "incident_occupancy_report_unavailable";
  const responses = [[() => new Response(null, { status: 409 }), "incidents_intervention"],
    [() => new Response(null, { status: 503 }), "incidents_paused"],
    [() => new Response(null, { status: 404 }), unavailable],
    [() => new Response("fake", { headers: { "Content-Type": "text/plain" } }), unavailable],
    [() => new Response(null, { headers: { "Content-Type": "application/pdf" } }), unavailable],
    [() => ({ ok: true, headers: new Headers({ "Content-Type": "application/pdf" }),
      blob: async () => ({ size: 8388609 }) }), unavailable]];
  for (const [invalid, error] of responses) {
    let response = invalid;
    const { model, requests } = await openedReport(() => response());
    const saves = [];
    const download = () => model.downloadOccupancyReport(entry, reference, report, () => true, blob => saves.push(blob));
    await download();
    assert.deepEqual(model.state.detail.report, { pending: false, value: null, error });
    assert.equal(saves.length, 0);
    assert.equal(requests.length, 3);
    response = pdf;
    await download();
    assert.equal(saves.length, 1);
    assert.equal(requests.length, 4);
  }
});

test("an obsolete report response is dropped before PDF retrieval or saving", async () => {
  for (const invalidated of ["during-request", "during-blob", "detail", "expiry"]) {
    let current = true, now = 0, release, begin, loaded = 0;
    const began = new Promise(resolve => { begin = resolve; });
    const payload = pdf();
    const { model, requests } = await openedReport(() => {
      if (invalidated === "during-request") return new Promise(resolve => { release = () => resolve(payload); });
      return { ok: true, headers: payload.headers, blob: () => new Promise(resolve => {
        loaded++; release = () => resolve(payload.blob()); begin();
      }) };
    }, () => now);
    const pending = model.downloadOccupancyReport(entry, reference, report, () => current, () => assert.fail("obsolete download"));
    if (invalidated !== "during-request") await began;
    if (invalidated === "detail") model.hideDetail();
    else if (invalidated === "expiry") now = 300000;
    else current = false;
    release();
    await pending;
    assert.equal(loaded, invalidated === "during-request" ? 0 : 1);
    if (invalidated === "expiry") assert.equal(model.state, null);
    else if (invalidated === "detail") assert.equal(model.state.detail, null);
    else assert.deepEqual(model.state.detail.report, { pending: false, value: null, error: "" });
    assert.equal(requests.length, 3);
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
