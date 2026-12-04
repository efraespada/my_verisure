import assert from "node:assert/strict";
import { test } from "node:test";
import { SvkSoundRead, svkSoundDevices, svkSoundOptions, svkSoundPreset, svkSoundScope } from "./svk-sound.js";

const scope = "a".repeat(64), device = { reference: "physical_" + "b".repeat(64), family: "VV", active: true };
const selected = { entry_id: "synthetic", reason: null, svk_sound_scope: scope, svk_sound_devices: [device.reference], devices: [device] };
const levels = { entry_exit: 62, general: null, voice: 90 };
const result = { entry_id: selected.entry_id, scope, reference: device.reference, levels, received_at: 1700000000, review: null, changed: null };
const baseline = { ...result, levels: { ...levels, general: 77 }, review: "d".repeat(32) };
const saved = { ...baseline, levels: { ...baseline.levels, voice: 75 }, review: "e".repeat(32), changed: true };

test("only a known active keypad can be selected from a current scoped catalog", () => {
  assert.equal(svkSoundScope(selected), scope);
  assert.equal(svkSoundScope({ ...selected, reason: "stale" }), null);
  assert.equal(svkSoundScope(), null);
  assert.deepEqual(svkSoundDevices(selected), [device]);
  for (const bad of [
    { svk_sound_devices: null }, { svk_sound_devices: Array(65).fill(device.reference) }, { devices: null },
    { devices: [null, { ...device, family: "MG" }, { ...device, active: false }, { ...device, reference: "VV02" }] },
    { svk_sound_devices: [] }, { svk_sound_scope: "unknown" },
  ]) assert.deepEqual(svkSoundDevices({ ...selected, ...bad }), []);
  assert.equal(svkSoundPreset("voice", 90), "very_high");
  assert.equal(svkSoundPreset("voice", 62), null);
  assert.equal(svkSoundPreset("missing", 90), null);
  assert.deepEqual(svkSoundOptions("voice"), [
    { level: 67, preset: "low" }, { level: 75, preset: "medium" },
    { level: 82, preset: "high" }, { level: 90, preset: "very_high" },
  ]);
});

test("one selected keypad read binds its opaque identity and expires on time", async () => {
  const calls = [];
  let now = 0;
  const read = new SvkSoundRead(async (...args) => { calls.push(args); return Response.json(result); }, () => {}, () => now);
  await read.readKeypad(selected, "VV02");
  assert.equal(calls.length, 0);
  await read.readKeypad(selected, device.reference);
  assert.deepEqual(calls, [["/api/my_verisure/svk_sound/synthetic", {
    method: "POST", headers: { "X-My-Verisure-Scope": scope, "X-My-Verisure-Device": "b".repeat(64) }, cache: "no-store", redirect: "error",
  }]]);
  assert.deepEqual(read.state.rows, { reference: device.reference, levels, receivedAt: 1700000000, review: null, changed: null });
  now = 300000;
  read.reconcile(selected);
  assert.equal(read.state, null);
});

test("a mismatched hardware receipt or malformed level cannot appear in the panel", async () => {
  for (const bad of [
    { reference: "physical_" + "f".repeat(64) }, { levels: { ...levels, serial: "private" } },
    { levels: { ...levels, general: "70" } }, { levels: { ...levels, voice: 62 } },
    { received_at: "1700000000" }, { received_at: 0 }, { received_at: 253402300800 },
    { review: 1 }, { review: "invalid" }, { review: baseline.review }, { changed: true },
  ]) {
    const read = new SvkSoundRead(async () => Response.json({ ...result, ...bad }), () => {});
    await read.readKeypad(selected, device.reference);
    assert.equal(read.state.error, "svk_sound_unavailable");
    assert.equal(read.state.rows, null);
  }
});

test("verification and backoff stop after one read and revocation discards a late result", async () => {
  for (const [status, error] of [[409, "verification"], [503, "paused"], [404, "unavailable"]]) {
    let packets = 0;
    const read = new SvkSoundRead(async () => { packets++; return new Response(null, { status }); }, () => {});
    await read.readKeypad(selected, device.reference);
    assert.equal(packets, 1);
    assert.equal(read.state.error, `svk_sound_${error}`);
  }
  let resolve;
  const read = new SvkSoundRead(() => new Promise(done => { resolve = done; }), () => {});
  const pending = read.readKeypad(selected, device.reference);
  read.reconcile({ ...selected, svk_sound_scope: null });
  resolve(Response.json(result));
  await pending;
  assert.equal(read.state, null);
});

test("sound changes bind the full reviewed preset set to one selected keypad", async () => {
  const calls = [];
  const sound = new SvkSoundRead(async (...args) => {
    calls.push(args);
    return Response.json(calls.length === 1 ? baseline : saved);
  }, () => {});
  sound.edit(selected, baseline.review, "voice", 75);
  await sound.save(selected, baseline.review);
  await sound.readKeypad(selected, device.reference);
  sound.edit(selected, saved.review, "voice", 75);
  sound.edit(selected, baseline.review, "voice", 70);
  assert.equal(sound.state.draft, undefined);
  await sound.save(selected, baseline.review);
  sound.edit(selected, baseline.review, "voice", 75);
  sound.edit(selected, baseline.review, "voice", 90);
  await sound.save(selected, baseline.review);
  sound.edit(selected, baseline.review, "voice", 75);
  await sound.save(selected, saved.review);
  assert.equal(calls.length, 1);
  await sound.save(selected, baseline.review);
  assert.deepEqual(calls[1], ["/api/my_verisure/svk_sound/synthetic", {
    method: "PUT", headers: { "X-My-Verisure-Scope": scope, "X-My-Verisure-Device": "b".repeat(64),
      "X-My-Verisure-Review": baseline.review, "Content-Type": "application/json" },
    body: JSON.stringify(saved.levels), cache: "no-store", redirect: "error",
  }]);
  assert.equal(sound.state.rows.changed, true);
  assert.deepEqual(sound.state.rows.levels, saved.levels);
  assert.equal(sound.state.draft, undefined);
});

test("sound changes need verified exact results and discard failed or expired drafts", async () => {
  for (const [response, error] of [
    [Response.json({ ...saved, levels: baseline.levels }), "unavailable"],
    [Response.json({ ...saved, review: null }), "unavailable"], [Response.json({ ...saved, changed: null }), "unavailable"],
    [new Response(null, { status: 412 }), "unconfirmed"], [new Response(null, { status: 428 }), "verify_result"],
  ]) {
    let packets = 0;
    const sound = new SvkSoundRead(async () => ++packets === 1 ? Response.json(baseline) : response, () => {});
    await sound.readKeypad(selected, device.reference);
    sound.edit(selected, baseline.review, "voice", 75);
    await sound.save(selected, baseline.review);
    assert.equal(sound.state.error, `svk_sound_${error}`);
    assert.equal(sound.state.rows, null);
    assert.equal(sound.state.draft, undefined);
    await sound.save(selected, baseline.review);
    assert.equal(packets, 2);
  }
  let now = 0, packets = 0;
  const sound = new SvkSoundRead(async () => { packets++; return Response.json(baseline); }, () => {}, () => now);
  await sound.readKeypad(selected, device.reference);
  sound.edit(selected, baseline.review, "voice", 75);
  now = 300000;
  await sound.save(selected, baseline.review);
  assert.equal(sound.state, null);
  assert.equal(packets, 1);
});
