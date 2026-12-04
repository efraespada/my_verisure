import assert from "node:assert/strict";
import { test } from "node:test";
import { InvoicesRead, invoiceScope } from "./invoices.js";

const scope = "e".repeat(64);
const entry = { entry_id: "fixture", invoice_scope: scope };
const reference = "1b".repeat(16);
const row = { date: "2026-10-15", reference };
const reply = { entry_id: "fixture", scope, invoices: [row], omitted: 0 };
const pdf = new Blob(["synthetic bytes"], { type: "application/pdf" });
const asPdf = () => new Response(pdf);
const yes = () => true;
const unexpectedSave = () => assert.fail("Unexpected document delivery");
const isList = path => path.includes("/invoices/");

test("the list and exact document use a separate authenticated on-demand request each", async () => {
  const calls = [], saved = [];
  const model = new InvoicesRead(async (path, request) => {
    calls.push([path, request]);
    return isList(path) ? Response.json(reply) : asPdf();
  }, () => {});
  assert.equal(invoiceScope(entry), scope);
  await model.read({ ...entry, invoice_scope: null });
  await model.download(entry, reference, yes, unexpectedSave);
  assert.equal(calls.length, 0);
  await model.read(entry);
  assert.deepEqual(model.state.rows, { invoices: [row], omitted: 0 });
  await model.download(entry, reference, () => false, unexpectedSave);
  await model.download(entry, "0".repeat(32), yes, unexpectedSave);
  await model.download(entry, reference, yes, (...args) => saved.push(args));
  const request = headers => ({ method: "POST", cache: "no-store", redirect: "error", headers });
  assert.deepEqual(calls, [
    ["/api/my_verisure/invoices/fixture", request({ "X-My-Verisure-Scope": scope })],
    ["/api/my_verisure/invoice_document/fixture", request({ "X-My-Verisure-Scope": scope, "X-My-Verisure-Invoice": reference })],
  ]);
  assert.equal(saved.length, 1);
  assert.equal(await saved[0][0].text(), "synthetic bytes");
  assert.equal(saved[0][1], "my-verisure-invoice.pdf");
});

test("only bounded, unambiguous date and reference rows are displayed", async () => {
  for (const invoices of [
    null, Array(257).fill(row), [row, row], [null], [{ ...row, account: "private" }], [{ ...row, date: 14 }],
    [{ ...row, date: "2026-02-31" }], [{ ...row, reference: 14 }], [{ ...row, reference: "invalid" }],
  ]) {
    const model = new InvoicesRead(async () => Response.json({ ...reply, invoices }), () => {});
    await model.read(entry);
    assert.equal(model.state.rows, null);
    assert.equal(model.state.error, "invoices_unavailable");
  }
  const model = new InvoicesRead(async () => Response.json({ ...reply, invoices: [{ ...row, date: null }], omitted: 1 }), () => {});
  await model.read(entry);
  assert.equal(model.state.rows.invoices[0].date, null);
  assert.equal(model.state.rows.omitted, 1);
});

test("a non-PDF, oversized, empty or failed response never triggers save", async () => {
  for (const [result, error] of [
    [new Response("", { status: 409 }), "invoices_verification"],
    [new Response("", { status: 503 }), "invoices_paused"],
    [new Response("", { status: 404 }), "invoice_download_unavailable"],
    [new Response("other"), "invoice_download_unavailable"],
    [new Response(new Blob([], { type: "application/pdf" })), "invoice_download_unavailable"],
    [new Response(new Blob([new Uint8Array(8 * 1024 * 1024 + 1)], { type: "application/pdf" })), "invoice_download_unavailable"],
  ]) {
    const model = new InvoicesRead(async path => isList(path) ? Response.json(reply) : result, () => {});
    await model.read(entry);
    await model.download(entry, reference, yes, unexpectedSave);
    assert.equal(model.state.error, error);
    assert.equal(model.state.downloading, false);
  }
});

test("only one operation is in flight and expiry or a newer selection suppresses stale bytes", async () => {
  for (const end of ["expire", "replace", "revoke", "reject", "revokeDuringBlob"]) {
    let active = true, now = 0, calls = 0, resolve, reject;
    const current = () => active;
    const model = new InvoicesRead(async (path) => {
      calls++;
      if (isList(path)) return Response.json(reply);
      return new Promise((ok, fail) => { resolve = ok; reject = fail; });
    }, () => {}, () => now);
    await model.read(entry);
    const pending = model.download(entry, reference, current, unexpectedSave);
    await model.download(entry, reference, current, unexpectedSave);
    await model.read(entry);
    assert.equal(calls, 2);
    if (end === "expire") now = 300000;
    if (end === "revoke") active = false;
    if (end === "replace" || end === "reject") {
      model.clear();
      await model.read(entry);
    }
    if (end === "reject") reject(new Error("late"));
    else if (end === "revokeDuringBlob") {
      resolve({ ok: true, headers: asPdf().headers, blob: async () => { active = false; return pdf; } });
    } else resolve(asPdf());
    await pending;
    assert.equal(model.state?.error ?? "", "");
    assert.equal(model.state?.downloading ?? false, false);
    if (end === "expire") assert.equal(model.state, null);
    if (end === "replace" || end === "reject") assert.deepEqual(model.state.rows.invoices, [row]);
  }
});
