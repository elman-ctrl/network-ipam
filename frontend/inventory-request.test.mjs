import test from "node:test";
import assert from "node:assert/strict";
import { createLatestRequest, existingSelection } from "./inventory-request.ts";

function deferred() {
  let resolve, reject;
  const promise = new Promise((a, b) => { resolve = a; reject = b; });
  return { promise, resolve, reject };
}

test("an older successful request cannot overwrite newer inventory", async () => {
  const load = createLatestRequest();
  const older = deferred(), newer = deferred(), applied = [];
  const first = load(() => older.promise, value => applied.push(value));
  const second = load(() => newer.promise, value => applied.push(value));
  newer.resolve("current");
  await second;
  older.resolve("stale");
  await first;
  assert.deepEqual(applied, ["current"]);
});

test("an older failed request does not surface an error after a new request starts", async () => {
  const load = createLatestRequest();
  const older = deferred(), newer = deferred(), applied = [];
  const first = load(() => older.promise, value => applied.push(value));
  const second = load(() => newer.promise, value => applied.push(value));
  older.reject(Error("old error"));
  await first;
  newer.resolve("current");
  await second;
  assert.deepEqual(applied, ["current"]);
});

test("latest failure propagates and does not allow an older response to apply", async () => {
  const load = createLatestRequest();
  const older = deferred(), newer = deferred(), applied = [];
  const first = load(() => older.promise, value => applied.push(value));
  const second = load(() => newer.promise, value => applied.push(value));
  const failed = assert.rejects(second, /current failure/);
  newer.reject(Error("current failure"));
  await failed;
  older.resolve("stale");
  await first;
  assert.deepEqual(applied, []);
});

test("refresh retains a valid subnet filter or resets an absent one", () => {
  assert.equal(existingSelection(0, [{id:2}]), 0);
  assert.equal(existingSelection(2, [{id:2}, {id:3}]), 2);
  assert.equal(existingSelection(1, [{id:2}]), 0);
  assert.equal(existingSelection(2, []), 0);
});
