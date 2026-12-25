"use client";

import { BookOpen, ExternalLink, RefreshCw, Square } from "lucide-react";
import Link from "next/link";
import { isApiError } from "@/lib/api/error";
import type { SourceItem } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { AiMark } from "@/components/layout/logo";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CardView, EmergencyBlock, type CardContext } from "./cards";
import type { Notice, Turn } from "./use-chat";

export const noticeText: Record<NonNullable<Notice>, string> = {
  no_key: "Trợ lý đang chạy ở chế độ cơ bản: trả lời theo tài liệu và lịch khám của bệnh viện.",
  no_consent: "Bạn chưa cho phép dùng Claude nên trợ lý chạy ở chế độ cơ bản.",
  budget: "Trợ lý nâng cao tạm hết hạn mức, đang trả lời ở chế độ cơ bản.",
  user_limit: "Bạn đã dùng hết lượt trợ lý nâng cao hôm nay, đang trả lời ở chế độ cơ bản.",
  claude_error: "Trợ lý nâng cao đang gián đoạn, câu này được trả lời ở chế độ cơ bản.",
};

/** Chỉ mở liên kết nội bộ hoặc https; mọi dạng khác (javascript:, //host) hiện như chữ thường. */
function sourceHref(href: string | null): string | null {
  if (!href) return null;
  return /^\/(?![/\\])/.test(href) || href.startsWith("https://") ? href : null;
}

function Sources({ items }: { items: readonly SourceItem[] }) {
  const linkClasses = "inline-flex items-center gap-1 rounded-sm font-medium text-primary-700 underline-offset-4 hover:underline";
  return (
    <div className="flex items-start gap-2 text-13 text-ink-muted" data-testid="ai-sources">
      <BookOpen aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">
        <p className="sr-only">Nguồn</p>
        <ul className="flex flex-col gap-1">
          {items.map((source) => {
            const href = sourceHref(source.href);
            const label = source.heading && source.heading !== source.title ? `${source.title} · ${source.heading}` : source.title;
            return (
              <li key={`${source.document_id}-${source.heading}`} className="flex flex-wrap items-center gap-x-2 gap-y-1">
                {href === null ? (
                  <span>{label}</span>
                ) : href.startsWith("/") ? (
                  <Link href={href} className={linkClasses}>
                    {label}
                  </Link>
                ) : (
                  <a href={href} target="_blank" rel="noreferrer noopener" className={linkClasses}>
                    {label}
                    <ExternalLink aria-hidden className="size-3.5" />
                  </a>
                )}
                {source.notice && (
                  <Badge tone="warning" size="sm" className="h-auto min-h-5 whitespace-normal">
                    {source.notice}
                  </Badge>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}

function Typing({ text }: { text: string }) {
  return (
    <p role="status" className="flex w-fit items-center gap-3 rounded-lg rounded-bl-sm border border-line bg-surface px-4 py-3 text-sm text-ink-muted shadow-xs">
      <span aria-hidden className="flex gap-1">
        {[0, 160, 320].map((delay) => (
          <span key={delay} style={{ animationDelay: `${delay}ms` }} className="size-1.5 animate-bounce rounded-full bg-primary-600" />
        ))}
      </span>
      {text}
    </p>
  );
}

interface TurnViewProps {
  turn: Turn;
  context: CardContext;
  onRetry: (turn: Turn) => void;
}

function TurnView({ turn, context, onRetry }: TurnViewProps) {
  const { user, answer } = turn;
  const thinking = answer.state === "streaming" && (answer.status !== null || (!answer.text && answer.cards.length === 0 && !answer.emergency));
  const canRetry = context.isLast && !context.busy && turn.request !== null;
  const needsLogin = isApiError(answer.error, "UNAUTHENTICATED", "SESSION_EXPIRED", "CHAT_GUEST_DISABLED");
  const notice = answer.notice === "claude_error" || answer.notice === "budget" || answer.notice === "user_limit" ? noticeText[answer.notice] : null;
  return (
    <li className="flex flex-col gap-4">
      {user && (
        <div className="flex animate-fade-in justify-end">
          <p className="max-w-[88%] rounded-lg rounded-br-sm bg-primary-700 px-4 py-3 text-sm leading-6 wrap-anywhere whitespace-pre-wrap text-on-primary shadow-sm sm:max-w-[70%]">
            <span className="sr-only">Bạn: </span>
            {user.text}
          </p>
        </div>
      )}
      <div className="flex items-start gap-3">
        <AiMark className="mt-0.5 size-8 max-sm:hidden" />
        <div className="flex min-w-0 flex-1 flex-col gap-3">
          <span className="sr-only">An Tâm AI: </span>
          {answer.emergency && <EmergencyBlock data={answer.emergency} />}
          {answer.text && (
            <p
              data-testid="ai-answer"
              aria-busy={answer.state === "streaming" || undefined}
              className="w-fit max-w-full rounded-lg rounded-bl-sm border border-line bg-surface px-4 py-3 text-sm leading-6 wrap-anywhere whitespace-pre-line shadow-xs"
            >
              {answer.text}
            </p>
          )}
          {thinking && <Typing text={answer.status ?? "Đang soạn câu trả lời"} />}
          {answer.sources.length > 0 && <Sources items={answer.sources} />}
          {notice && <p className="text-13 text-ink-muted">{notice}</p>}
          {answer.cards.map((card, index) => (
            <CardView key={`${card.type}-${index}`} card={card} context={context} />
          ))}
          {answer.state === "failed" && needsLogin && <CardView card={{ type: "login", message: errorMessage(answer.error) }} context={context} />}
          {answer.state === "failed" && !needsLogin && (
            <Alert
              tone="danger"
              data-testid="chat-error"
              action={
                canRetry && (
                  <Button size="sm" variant="secondary" onClick={() => onRetry(turn)} data-testid="chat-retry">
                    <RefreshCw aria-hidden />
                    Gửi lại
                  </Button>
                )
              }
            >
              {errorMessage(answer.error)}
            </Alert>
          )}
          {answer.state === "stopped" && (
            <div className="flex flex-wrap items-center gap-3 text-13 text-ink-muted">
              <span className="flex items-center gap-1.5">
                <Square aria-hidden className="size-3.5" />
                {turn.request ? "Bạn đã dừng câu trả lời này." : "Tin này chưa có câu trả lời."}
              </span>
              {canRetry && (
                <Button size="sm" variant="ghost" onClick={() => onRetry(turn)} data-testid="chat-retry">
                  <RefreshCw aria-hidden />
                  Gửi lại
                </Button>
              )}
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

interface MessageListProps {
  turns: readonly Turn[];
  context: Omit<CardContext, "isLast">;
  onRetry: (turn: Turn) => void;
}

export function MessageList({ turns, context, onRetry }: MessageListProps) {
  return (
    <ol aria-label="Nội dung trò chuyện" className="flex flex-col gap-6">
      {turns.map((turn, index) => (
        <TurnView key={turn.key} turn={turn} context={{ ...context, isLast: index === turns.length - 1 }} onRetry={onRetry} />
      ))}
    </ol>
  );
}
