"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type ApiResponse } from "@/lib/api/client";
import { streamChat } from "@/lib/api/sse";
import type { ChatAction, ChatCard, ChatEngine, ChatEvent, ChatMessage, EmergencyData, SourceItem } from "@/lib/api/types";
import { getServerNow } from "@/lib/clock";
import { toast } from "@/components/ui/toast";
import { HOLD_KEY, isSlotsQuery } from "@/features/booking/queries";

export const CONVERSATIONS_KEY = ["chat", "conversations"] as const;
export const conversationKey = (id: string) => ["chat", "conversation", id] as const;
export type Notice = Extract<ChatEvent, { event: "meta" }>["data"]["notice"];
type Conversation = ApiResponse<"get", "/chat/conversations/{conversation_id}">;

export interface Turn {
  /** Trùng `client_message_id` của tin người dùng; tin cũ tải về thì dùng id của máy chủ. */
  key: string;
  user: { text: string; at: string | null } | null;
  /** Yêu cầu đã gửi, giữ lại để Gửi lại đúng tin đó. null với tin tải từ máy chủ. */
  request: { text: string; action: ChatAction | null } | null;
  answer: {
    state: "streaming" | "done" | "stopped" | "failed";
    text: string;
    status: string | null;
    engine: ChatEngine | null;
    notice: Notice;
    sources: SourceItem[];
    cards: ChatCard[];
    emergency: EmergencyData | null;
    error: ApiError | null;
  };
}

const emptyAnswer: Turn["answer"] = { state: "streaming", text: "", status: null, engine: null, notice: null, sources: [], cards: [], emergency: null, error: null };

/** Lịch sử là danh sách tin xen kẽ; gom từng cặp hỏi, đáp thành lượt. */
export function turnsFrom(messages: readonly ChatMessage[]): Turn[] {
  const turns: Turn[] = [];
  for (const message of messages) {
    if (message.role === "user") {
      turns.push({ key: message.id, user: { text: message.content, at: message.created_at }, request: null, answer: { ...emptyAnswer, state: "stopped" } });
      continue;
    }
    const answer: Turn["answer"] = {
      ...emptyAnswer,
      state: "done",
      text: message.content,
      engine: message.engine,
      sources: message.sources,
      // Lượt cấp cứu không bao giờ hiện thẻ đặt lịch.
      cards: message.emergency ? [] : message.cards,
      emergency: message.emergency,
    };
    const last = turns.at(-1);
    if (last && last.answer.state === "stopped") last.answer = answer;
    else turns.push({ key: message.id, user: null, request: null, answer });
  }
  return turns;
}

function applyEvent(answer: Turn["answer"], event: ChatEvent): Turn["answer"] {
  switch (event.event) {
    case "meta":
      return { ...answer, engine: event.data.engine, notice: event.data.notice };
    case "status":
      return { ...answer, status: event.data.text };
    case "delta":
      return { ...answer, status: null, text: answer.text + event.data.text };
    case "sources":
      return { ...answer, sources: event.data.items };
    case "card":
      // Đã báo cấp cứu thì thẻ tới sau cũng bị bỏ.
      return answer.emergency ? answer : { ...answer, status: null, cards: [...answer.cards, event.data] };
    case "emergency":
      return { ...answer, status: null, cards: [], sources: [], emergency: event.data };
    case "error":
      return { ...answer, status: null, error: new ApiError(event.data.code, event.data.message, 200) };
    case "done":
      return { ...answer, status: null, state: answer.error || event.data.stop_reason === "error" ? "failed" : "done" };
  }
}

interface UseChatOptions {
  initial?: Conversation;
  /** Máy chủ vừa cấp id cho hội thoại mới. */
  onConversation: (id: string) => void;
}

export function useChat({ initial, onConversation }: UseChatOptions) {
  const client = useQueryClient();
  const [turns, setTurns] = useState<Turn[]>(() => (initial ? turnsFrom(initial.messages) : []));
  const [locked, setLocked] = useState(initial?.locked ?? false);
  const [title, setTitle] = useState(initial?.title ?? null);
  const [triageOpen, setTriageOpen] = useState(initial?.triage_pending ?? false);
  const [streaming, setStreaming] = useState(false);
  const conversationId = useRef<string | null>(initial?.id ?? null);
  const controller = useRef<AbortController | null>(null);

  // Rời trang hoặc đổi hội thoại thì ngắt luồng đang chảy.
  useEffect(() => () => controller.current?.abort(), []);

  const update = (key: string, change: (answer: Turn["answer"]) => Turn["answer"]) =>
    setTurns((old) => old.map((turn) => (turn.key === key ? { ...turn, answer: change(turn.answer) } : turn)));

  async function run(key: string, request: { text: string; action: ChatAction | null }) {
    const abort = new AbortController();
    controller.current = abort;
    setStreaming(true);
    try {
      const options: Parameters<typeof streamChat>[1] = {
        signal: abort.signal,
        onEvent: (event) => {
          if (abort.signal.aborted) return;
          update(key, (answer) => applyEvent(answer, event));
          if (event.event === "meta") {
            setTitle(event.data.title);
            if (conversationId.current !== event.data.conversation_id) {
              conversationId.current = event.data.conversation_id;
              onConversation(event.data.conversation_id);
            }
          }
          if (event.event === "card") {
            if (event.data.type === "triage") setTriageOpen(true);
            if (event.data.type === "booking" || event.data.type === "hold_exists") {
              const { hold } = event.data;
              // Thẻ đặt lịch dùng chung giữ chỗ với trang đặt lịch; bỏ câu trả lời cũ đang bay nếu có.
              void client.cancelQueries({ queryKey: HOLD_KEY }).then(() => client.setQueryData(HOLD_KEY, { hold, server_now: hold.server_now }));
            }
          }
          if (event.event === "emergency") {
            setTriageOpen(false);
            setLocked(true);
            // Máy chủ nhả giờ mà hội thoại này đang giữ: trang đặt lịch không được hiện thanh giữ chỗ cũ.
            void client.invalidateQueries({ queryKey: HOLD_KEY });
            void client.invalidateQueries({ predicate: isSlotsQuery });
            // Thông báo nổi cũ có thể che nút gọi cấp cứu.
            toast.dismiss();
          }
          if (event.event === "done") setLocked((old) => old || event.data.locked);
        },
      };
      const post = () => streamChat({ conversation_id: conversationId.current, client_message_id: key, ...request }, options);
      try {
        await post();
      } catch (cause) {
        // Máy chủ không có hội thoại này, ví dụ lượt cấp cứu trước không lưu được: gửi lại một lần ở hội thoại mới.
        // Khóa đặt lịch trên màn hình vẫn giữ, vì cảnh báo cấp cứu còn đang hiện.
        const missing = cause instanceof ApiError && cause.code === "NOT_FOUND" && cause.status === 404;
        if (!missing || conversationId.current === null || abort.signal.aborted) throw cause;
        conversationId.current = null;
        setTriageOpen(false);
        await post();
      }
    } catch (cause) {
      // Người dùng bấm Dừng: phần đã nhận vẫn giữ lại.
      if (abort.signal.aborted) update(key, (answer) => ({ ...answer, state: "stopped", status: null }));
      else update(key, (answer) => ({ ...answer, state: "failed", status: null, error: cause instanceof ApiError ? cause : new ApiError("INTERNAL", "", 0) }));
    } finally {
      if (controller.current === abort) {
        controller.current = null;
        setStreaming(false);
      }
      void client.invalidateQueries({ queryKey: CONVERSATIONS_KEY });
    }
  }

  function send(text: string, action: ChatAction | null = null) {
    const trimmed = text.trim();
    if (!trimmed || controller.current) return;
    const key = crypto.randomUUID();
    const now = getServerNow() ?? Date.now();
    const request = { text: trimmed, action };
    setTurns((old) => [...old, { key, user: { text: trimmed, at: new Date(now).toISOString() }, request, answer: emptyAnswer }]);
    if (action?.type === "triage_answer") setTriageOpen(false);
    void run(key, request);
  }

  /** Gửi lại đúng tin đó với cùng `client_message_id`: máy chủ không ghi thành hai tin. */
  function retry(turn: Turn) {
    if (controller.current || !turn.request) return;
    update(turn.key, () => emptyAnswer);
    void run(turn.key, turn.request);
  }

  /**
   * Khách vừa đăng nhập ngay trong khung chat: làm tiếp yêu cầu cuối. Hội thoại của khách gắn với cookie khách
   * nên yêu cầu được đưa sang hội thoại mới của tài khoản. Đang dở câu hỏi an toàn thì không mang sang.
   */
  function continueAfterLogin() {
    const last = turns.at(-1);
    if (!last?.request || locked || triageOpen || controller.current) return;
    conversationId.current = null;
    send(last.request.text, last.request.action);
  }

  const stop = useCallback(() => controller.current?.abort(), []);

  return { turns, streaming, locked, title, triageOpen, send, retry, stop, continueAfterLogin };
}

export type Chat = ReturnType<typeof useChat>;

