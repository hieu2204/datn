import assert from "node:assert/strict";
import { test } from "node:test";
import { createSseParser, type SseMessage } from "./sse-parser.ts";

function parse(chunks: string[]): SseMessage[] {
  const messages: SseMessage[] = [];
  const parser = createSseParser((message) => messages.push(message));
  chunks.forEach((chunk) => parser.push(chunk));
  return messages;
}

const stream = 'event: meta\ndata: {"a":1}\n\n: ping\n\nevent: delta\ndata: {"text":"Xin chào"}\n\n';
const expected = [
  { event: "meta", data: '{"a":1}' },
  { event: "delta", data: '{"text":"Xin chào"}' },
];

test("đọc đúng dù mẩu mạng cắt ở bất kỳ ký tự nào", () => {
  for (const text of [stream, stream.replaceAll("\n", "\r\n")]) {
    assert.deepEqual(parse([text]), expected);
    assert.deepEqual(parse([...text]), expected);
    for (let cut = 1; cut < text.length; cut += 1) assert.deepEqual(parse([text.slice(0, cut), text.slice(cut)]), expected);
  }
});

test("chưa có dòng trống thì chưa phát sự kiện", () => {
  assert.deepEqual(parse(["event: done\ndata: {}\n"]), []);
});
