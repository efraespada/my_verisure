import { test } from "node:test";
import assert from "node:assert/strict";

import { PartitionedUsersRead, partitionedUsersScope, partitionPermissionLabels } from "./partitioned-users.js";

const scope = "b".repeat(64), selected = { entry_id: "one", partitioned_users_scope: scope };
const mode = { id: "M1", enter: true, leave: false };
const partition = { id: "P1", modes: [mode] };
const user = { alias: "Fixture <literal>", role: "OWNER", app_access: false, has_pin: true, partitions: [partition] };
const success = body => ({ ok: true, json: async () => ({ entry_id: "one", scope, ...body }) });

function fixture(replies) {
  const calls = [];
  const flow = new PartitionedUsersRead(async (...request) => {
    calls.push(request);
    return replies.shift();
  }, () => {}, () => 0);
  return { flow, calls };
}

test("the roster is opened explicitly over private HTTP and retains explicit false flags", async () => {
  const { flow, calls } = fixture([success({ users: [user, { alias: null, role: null, app_access: null, has_pin: null,
    partitions: [{ id: "P2", modes: null }] }] }), success({ users: [] })]);
  assert.equal(partitionedUsersScope({ entry_id: "one" }), null);
  await flow.read({ entry_id: "one" });
  assert.deepEqual(calls, []);
  await flow.read(selected);
  assert.deepEqual(calls[0], ["/api/my_verisure/partitioned_users/one", { method: "POST",
    headers: { "X-My-Verisure-Scope": scope }, cache: "no-store", redirect: "error" }]);
  assert.deepEqual(flow.state.rows[0], user);
  assert.equal(flow.state.rows[1].partitions[0].modes, null);
  flow.reconcile({ ...selected, partitioned_users_scope: "d".repeat(64) });
  assert.equal(flow.state, null);
  await flow.read(selected);
  assert.deepEqual(flow.state.rows, []);
  flow.clear();
  assert.equal(flow.state, null);
});

test("a malformed user, foreign envelope or duplicate permission identifiers stays unavailable", async () => {
  const invalidUsers = [
    { users: null }, { users: Array(257).fill(user) }, { users: [{}] },
    ...[
      { alias: "" }, { alias: "a".repeat(129) }, { alias: "a\nb" }, { alias: 2 },
      { role: "invalid role" }, { app_access: 1 }, { has_pin: "true" },
      { partitions: null, email: "private" }, { partitions: {} }, { partitions: Array(65).fill(partition) },
      { partitions: [{ id: false, modes: [] }] }, { partitions: [{ id: "P1", modes: [{ id: "M1" }] }] },
      { partitions: [{ id: "P1", modes: [{ ...mode, id: "bad id" }] }] },
      { partitions: [{ id: "P1", modes: [{ ...mode, enter: 1 }] }] },
      { partitions: [{ id: "P1", modes: [{ ...mode, leave: 0 }] }] },
      { partitions: [partition, partition] }, { partitions: [{ id: "P1", modes: [mode, mode] }] },
    ].map(patch => ({ users: [{ ...user, ...patch }] })),
    { scope: "f".repeat(64), users: [user] },
  ];
  for (const body of invalidUsers) {
    const { flow } = fixture([success(body)]);
    await flow.read(selected);
    assert.equal(flow.state.rows, null);
    assert.equal(flow.state.error, "partitioned_users_unavailable");
  }
});

test("pause, verification and unknown failures remain local and require another explicit read", async () => {
  for (const [status, error] of [[409, "partitioned_users_verification"], [503, "partitioned_users_paused"], [404, "partitioned_users_unavailable"]]) {
    const { flow, calls } = fixture([{ ok: false, status }]);
    await flow.read(selected);
    assert.equal(flow.state.rows, null);
    assert.equal(flow.state.error, error);
    assert.equal(calls.length, 1);
  }
});

test("friendly labels use only fresh, unambiguous exact matches from the local panel receipt", () => {
  const receipt = { state: "confirmed", source: "alarm_partitions", observed_at: 1000, value: 1 };
  const row = { kind: "partitioned", partition_id: "P1", mode_id: "M1", partition_name: "Fixture floor", mode_label: "Fixture mode",
    settings: { entry_time: receipt, exit_time: receipt } };
  const resource = (character, fields = {}) => ({ ...row, reference: "panel_" + character.repeat(64), ...fields });
  const view = { panel_delays: { kind: "partitioned", read: receipt, resources: [
    resource("a"), resource("b", { mode_id: "M2", mode_label: "Night" }),
    resource("c", { partition_id: "P2", partition_name: "One", mode_label: "First" }),
    resource("d", { partition_id: "P2", partition_name: "Two", mode_label: "Second" }),
  ] } };
  const labels = partitionPermissionLabels(view, 1000);
  assert.equal(labels.partition("P1"), "Fixture floor");
  assert.equal(labels.mode("P1", "M1"), "Fixture mode");
  assert.equal(labels.mode("P1", "M2"), "Night");
  assert.equal(labels.partition("P2"), "P2");
  assert.equal(labels.mode("P2", "M1"), "M1");
  assert.equal(labels.mode("P3", "M1"), "M1");
  assert.equal(partitionPermissionLabels(view, 1300).partition("P1"), "P1");
  assert.equal(partitionPermissionLabels({}, 1000).mode("P1", "M1"), "M1");
});
