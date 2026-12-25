import { syncServerClockFrom } from "../clock";
import { ApiError, errorFromFetch, errorFromResponse } from "./error";
import { API_PREFIX } from "./request";
import { createSseParser } from "./sse-parser";
import type { ChatEvent, ChatRequest } from "./types";

const EVENT_NAMES: ReadonlySet<string> = new Set<ChatEvent["event"]>([
  "meta",
  "status",
  "delta",
  "sources",
  "card",
  "emergency",
  "error",
  "done",
]);

interface StreamChatOptions {
  onEvent: (event: ChatEvent) => void;
  /** Nút Dừng: gọi `controller.abort()`; lời hứa bị từ chối với AbortError. */
  signal?: AbortSignal;
}

/**
 * Gửi một lượt chat và phát từng sự kiện (hợp đồng mục 9). Xong khi nhận `done`.
 * Lỗi trước khi mở stream và stream đứt giữa chừng đều ném ApiError.
 */
export async function streamChat(body: ChatRequest, { onEvent, signal }: StreamChatOptions): Promise<void> {
  const response = await fetch(`${API_PREFIX}/chat/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(body),
    signal,
    credentials: "same-origin",
    cache: "no-store",
  }).catch((cause: unknown) => {
    throw errorFromFetch(cause, signal);
  });
  if (!response.ok) throw await errorFromResponse(response);
  if (!response.body) throw new ApiError("STREAM_INTERRUPTED", "", response.status);

  let finished = false;
  const parser = createSseParser(({ event, data }) => {
    // Sự kiện lạ (phiên bản API mới hơn) thì bỏ qua thay vì làm hỏng cả lượt.
    if (!EVENT_NAMES.has(event)) return;
    const payload: unknown = JSON.parse(data);
    syncServerClockFrom(payload);
    if (event === "done") finished = true;
    onEvent({ event, data: payload } as ChatEvent);
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  try {
    while (!finished) {
      const { done, value } = await reader.read().catch((cause: unknown) => {
        if (signal?.aborted) throw cause;
        throw new ApiError("STREAM_INTERRUPTED", "", response.status);
      });
      if (done) break;
      parser.push(decoder.decode(value, { stream: true }));
    }
  } finally {
    // Không chờ: hủy một luồng đã lỗi sẽ bị từ chối và không còn gì để xử lý.
    void reader.cancel().catch(() => undefined);
  }
  if (!finished) throw new ApiError("STREAM_INTERRUPTED", "", response.status);
}
