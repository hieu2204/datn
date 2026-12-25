export interface SseMessage {
  event: string;
  data: string;
}

/**
 * Bộ đọc text/event-stream theo từng mẩu. Mẩu mạng có thể cắt giữa dòng, giữa cặp \r\n;
 * dòng bắt đầu bằng ":" (ping) bị bỏ qua. Gọi `push` với chuỗi đã giải mã UTF-8.
 */
export function createSseParser(onMessage: (message: SseMessage) => void) {
  let buffer = "";
  let event = "";
  let data: string[] = [];

  function readLine(line: string) {
    if (line === "") {
      if (data.length > 0) onMessage({ event: event || "message", data: data.join("\n") });
      event = "";
      data = [];
      return;
    }
    if (line.startsWith(":")) return;
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    const value = colon === -1 ? "" : line.slice(colon + 1).replace(/^ /, "");
    if (field === "event") event = value;
    else if (field === "data") data.push(value);
  }

  return {
    push(chunk: string) {
      buffer += chunk;
      for (;;) {
        const match = /\r\n|\n|\r/.exec(buffer);
        // "\r" ở cuối mẩu có thể là nửa đầu của "\r\n": chờ mẩu sau.
        if (!match || (match[0] === "\r" && match.index === buffer.length - 1)) return;
        const line = buffer.slice(0, match.index);
        buffer = buffer.slice(match.index + match[0].length);
        readLine(line);
      }
    },
  };
}
