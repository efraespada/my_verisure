import { test } from "node:test";
import assert from "node:assert/strict";
import { entryRoute } from "./entry-route.js";

test("internal device links request exactly one bounded local entry", () => {
  assert.deepEqual(entryRoute(""), { requested: false, invalid: false, entryId: null });
  assert.deepEqual(entryRoute("?"), { requested: false, invalid: false, entryId: null });
  for (const id of ["entry-1", "ENTRY_2", "x".repeat(128)]) assert.deepEqual(entryRoute("?config_entry_id=" + id), { requested: true, invalid: false, entryId: id });
  assert.equal(entryRoute("?config_entry_id=ENTRY%5F2").entryId, "ENTRY_2");
});

test("malformed or action-bearing links never fall back to another installation", () => {
  for (const search of [null, "x".repeat(1025), "?other=one", "?config_entry_id=", "?config_entry_id=one&config_entry_id=two",
    "?config_entry_id=one&wifi_passphrase=PRIVATE", "?config_entry_id=bad%20id", "?config_entry_id=" + "x".repeat(129), "?config_entry_id=%00", "?config_entry_id=../other"]) {
    const result = entryRoute(search);
    assert.deepEqual(result, { requested: true, invalid: true, entryId: null });
    assert(!JSON.stringify(result).includes("PRIVATE"));
  }
});
