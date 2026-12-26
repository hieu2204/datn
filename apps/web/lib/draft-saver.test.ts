import assert from "node:assert/strict";
import { test } from "node:test";
import { createDraftSaver } from "./draft-saver.ts";

/** Máy chủ giả: mỗi lượt lưu chờ tới khi test cho qua. */
function setup() {
  const calls: { key: string; text: string; ok: () => void; fail: () => void }[] = [];
  const saver = createDraftSaver({
    delayMs: 100,
    now: () => 42,
    save: (key, text) => new Promise<void>((resolve, reject) => calls.push({ key, text, ok: resolve, fail: () => reject(new Error("mất mạng")) })),
  });
  return { calls, saver };
}
const settled = () => new Promise<void>((resolve) => setImmediate(resolve));

test("gõ liên tục vẫn lưu đều, mỗi lần đúng nội dung mới nhất", async (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const { calls, saver } = setup();
  saver.edit("A", "a");
  context.mock.timers.tick(60);
  saver.edit("A", "ab");
  context.mock.timers.tick(40);
  assert.deepEqual(calls.map(({ text }) => text), ["ab"]);
  calls[0]!.ok();
  await settled();
  assert.deepEqual(saver.get("A"), { text: "ab", status: "saved", savedAt: 42 });
  assert.equal(saver.hasUnsaved(), false);
});

test("gõ tiếp lúc đang lưu: chờ lượt trước xong rồi lưu lượt sau", async () => {
  const { calls, saver } = setup();
  saver.edit("A", "một");
  const done = saver.flush("A");
  saver.edit("A", "một hai");
  assert.equal(calls.length, 1);
  calls[0]!.ok();
  await settled();
  assert.equal(calls.length, 2);
  assert.equal(calls[1]!.text, "một hai");
  assert.equal(saver.hasUnsaved(), true);
  calls[1]!.ok();
  assert.equal(await done, true);
  assert.equal(saver.get("A")?.status, "saved");
});

test("lưu lỗi thì giữ nguyên chữ, lưu lại được", async () => {
  const { calls, saver } = setup();
  saver.edit("A", "dặn dò");
  const first = saver.flush();
  calls[0]!.fail();
  assert.equal(await first, false);
  assert.equal(saver.get("A")?.text, "dặn dò");
  assert.equal(saver.hasFailed(), true);
  const second = saver.flush();
  calls[1]!.ok();
  assert.equal(await second, true);
  assert.equal(saver.hasFailed(), false);
});

test("settle chờ lượt đang chạy và hủy lượt đang hẹn", async (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const { calls, saver } = setup();
  saver.edit("A", "x");
  await saver.settle("A");
  context.mock.timers.tick(1_000);
  assert.equal(calls.length, 0);
  assert.equal(saver.get("A")?.text, "x");
});

test("người khác đăng nhập thì không thấy nháp của người trước", () => {
  const { saver } = setup();
  saver.claim("bs-1");
  saver.edit("A", "riêng tư");
  saver.claim("bs-1");
  assert.equal(saver.get("A")?.text, "riêng tư");
  saver.claim("bs-2");
  assert.equal(saver.get("A"), undefined);
});
