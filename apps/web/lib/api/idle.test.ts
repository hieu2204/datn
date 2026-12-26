import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { IDLE_AFTER_MS, markIdle, trackActivity } from "./idle.ts";

const scope = globalThis as unknown as { window?: EventTarget };
/** Giá trị X-User-Idle mà một yêu cầu gửi lúc này sẽ mang theo. */
function sent(): string | null {
  const headers = new Headers();
  markIdle(headers);
  return headers.get("X-User-Idle");
}

beforeEach(() => {
  scope.window = new EventTarget();
});
afterEach(() => {
  delete scope.window;
});

test("chỉ gửi X-User-Idle sau 2 phút không thao tác, thao tác lại thì thôi", (context) => {
  const target = scope.window!;
  context.mock.timers.enable({ apis: ["Date"], now: 0 });
  const stop = trackActivity();
  context.mock.timers.tick(IDLE_AFTER_MS - 1);
  assert.equal(sent(), null);
  context.mock.timers.tick(1);
  assert.equal(sent(), "1");
  target.dispatchEvent(new Event("keydown"));
  assert.equal(sent(), null);
  stop();
});

test("tắt theo dõi thì gỡ lắng nghe và không gửi nữa", (context) => {
  const target = scope.window!;
  let listeners = 0;
  const add = target.addEventListener.bind(target);
  const remove = target.removeEventListener.bind(target);
  target.addEventListener = (...args: Parameters<EventTarget["addEventListener"]>) => (listeners++, add(...args));
  target.removeEventListener = (...args: Parameters<EventTarget["removeEventListener"]>) => (listeners--, remove(...args));
  context.mock.timers.enable({ apis: ["Date"], now: 0 });
  const stopFirst = trackActivity();
  const added = listeners;
  const stopSecond = trackActivity();
  assert.equal(listeners, added);
  stopFirst();
  stopFirst();
  assert.equal(listeners, added);
  stopSecond();
  assert.equal(listeners, 0);
  context.mock.timers.tick(IDLE_AFTER_MS * 2);
  assert.equal(sent(), null);
});
