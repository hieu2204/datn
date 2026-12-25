"use client";

import { SendHorizontal, Square } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { cn } from "@/lib/cn";
import { Chip } from "@/components/ui/chip";

export const MESSAGE_MAX = 1000;

interface ComposerProps {
  streaming: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  suggestions?: readonly string[];
  initialText?: string;
}

export function Composer({ streaming, onSend, onStop, suggestions = [], initialText = "" }: ComposerProps) {
  const [text, setText] = useState(initialText);
  const input = useRef<HTMLTextAreaElement>(null);

  // Màn chạm thì không tự mở bàn phím ảo che mất nội dung.
  useEffect(() => {
    if (window.matchMedia("(pointer: fine)").matches) input.current?.focus({ preventScroll: true });
  }, []);

  function submit() {
    if (streaming || !text.trim()) return;
    onSend(text);
    setText("");
  }

  function handleKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    // isComposing: Enter đang chốt chữ của bộ gõ tiếng Việt, không phải gửi.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    submit();
  }

  const near = text.length > MESSAGE_MAX * 0.8;
  return (
    <div className="sticky bottom-0 z-20 -mx-4 bg-linear-to-t from-page from-85% to-transparent px-4 pt-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] md:-mx-6 md:px-6">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
        className="flex items-end gap-2 rounded-lg border border-line-strong bg-surface p-2 pl-4 shadow-md transition-[border-color,box-shadow] focus-within:border-primary-600 focus-within:ring-3 focus-within:ring-ring/35"
      >
        <label htmlFor="chat-input" className="sr-only">
          Tin nhắn gửi trợ lý
        </label>
        <textarea
          ref={input}
          id="chat-input"
          data-testid="chat-input"
          rows={1}
          maxLength={MESSAGE_MAX}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={handleKey}
          enterKeyHint="send"
          placeholder="Nhập tin nhắn…"
          className="field-sizing-content max-h-40 min-h-11 flex-1 resize-none bg-transparent py-2.5 text-base outline-none placeholder:text-ink-muted lg:text-sm lg:leading-6"
        />
        {near && (
          <span className={cn("self-center text-xs tabular-nums", text.length >= MESSAGE_MAX ? "text-danger" : "text-ink-muted")}>
            {text.length}/{MESSAGE_MAX}
          </span>
        )}
        {streaming ? (
          <button type="button" data-testid="chat-stop" onClick={onStop} aria-label="Dừng trả lời" className="flex size-11 shrink-0 items-center justify-center rounded-full bg-ink text-surface transition-transform hover:scale-105">
            <Square aria-hidden className="size-4 fill-current" />
          </button>
        ) : (
          <button
            type="submit"
            data-testid="chat-send"
            disabled={!text.trim()}
            aria-label="Gửi tin nhắn"
            className="flex size-11 shrink-0 items-center justify-center rounded-full bg-primary-600 text-on-primary shadow-sm transition-[background-color,transform,opacity] hover:scale-105 hover:bg-primary-700 disabled:scale-100 disabled:opacity-45"
          >
            <SendHorizontal aria-hidden className="size-5" />
          </button>
        )}
      </form>
      {suggestions.length > 0 && (
        <div className="mt-2.5 flex gap-2 overflow-x-auto scrollbar-none max-md:hidden">
          {suggestions.slice(0, 3).map((suggestion) => (
            <Chip key={suggestion} disabled={streaming} onClick={() => onSend(suggestion)}>
              {suggestion}
            </Chip>
          ))}
        </div>
      )}
      <p className="mt-2 text-13 text-ink-muted max-md:text-center">
        Trợ lý AI có thể sai, không thay thế chẩn đoán của bác sĩ.{" "}
        <Link href="/bao-mat" className="touch-target rounded-sm underline-offset-4 hover:text-primary-700 hover:underline">
          Xem cách AI làm việc
        </Link>
      </p>
    </div>
  );
}
