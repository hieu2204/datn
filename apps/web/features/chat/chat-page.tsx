"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, History as HistoryIcon, ShieldAlert } from "lucide-react";
import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, type ApiResponse } from "@/lib/api/client";
import type { ChatAction, ChatEngine } from "@/lib/api/types";
import { EngineBadge } from "@/components/domain/status-badge";
import { AiMark } from "@/components/layout/logo";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { LoginForm } from "@/features/booking/login-dialog";
import { StaffNotice } from "@/features/booking/patient-gate";
import { useMe } from "@/lib/session";
import { EMERGENCY_TEXT } from "@/lib/site";
import { Composer, MESSAGE_MAX } from "./composer";
import { CHAT_STATUS_KEY, ConsentDialog } from "./consent-dialog";
import { History } from "./history";
import { MessageList, noticeText } from "./message-list";
import { conversationKey, useChat } from "./use-chat";

type Conversation = ApiResponse<"get", "/chat/conversations/{conversation_id}">;
type ChatStatus = ApiResponse<"get", "/chat/status">;

const DECLINED_KEY = "antam-ai-consent-declined";
/** Cách đáy trang chừng này thì vẫn coi là đang theo dõi câu trả lời mới. */
const STICK_DISTANCE = 160;

function Header({ engine, status, onHistory, onEnableClaude }: { engine: ChatEngine | null; status: ChatStatus | undefined; onHistory: () => void; onEnableClaude: (() => void) | null }) {
  const reason = status?.reason ? noticeText[status.reason] : null;
  return (
    <div className="flex items-center gap-3 rounded-lg border border-line bg-surface p-3.5 shadow-sm sm:gap-4 sm:p-4">
      <AiMark className="size-11 rounded-md shadow-sm" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h1 className="text-lg font-semibold">An Tâm AI</h1>
          {engine && <EngineBadge engine={engine} />}
        </div>
        <p className="mt-0.5 text-13 text-ink-muted">
          {reason ?? "Trả lời kèm nguồn, giúp tìm khoa, bác sĩ và giữ giờ khám."}
          {onEnableClaude && (
            <>
              {" "}
              <button type="button" onClick={onEnableClaude} className="touch-target rounded-sm font-medium text-primary-700 hover:underline">
                Xem lại lựa chọn
              </button>
            </>
          )}
        </p>
      </div>
      <Button variant="ghost" size="icon" onClick={onHistory} aria-label="Lịch sử trò chuyện" className="lg:hidden">
        <HistoryIcon aria-hidden />
      </Button>
    </div>
  );
}

function Welcome({ name, suggestions, disabled, onPick }: { name: string | null; suggestions: readonly string[]; disabled: boolean; onPick: (text: string) => void }) {
  return (
    <div className="flex animate-fade-in flex-col gap-4">
      <section className="relative isolate overflow-hidden rounded-2xl bg-ai p-6 text-on-dark shadow-md sm:p-8">
        <div aria-hidden className="absolute inset-y-0 right-0 -z-10 w-1/2 opacity-35 [mask-image:linear-gradient(to_right,transparent,black)] max-sm:hidden">
          <Image src="/images/hero/consult.webp" loading="eager" alt="" fill sizes="25rem" className="object-cover object-[70%_25%]" />
        </div>
        <p className="eyebrow text-on-dark-muted">Trợ lý Bệnh viện An Tâm</p>
        <h2 className="mt-2 max-w-md text-2xl font-bold sm:text-3xl">{name ? `Chào ${name}, bạn cần giúp gì?` : "Chào bạn, bạn cần giúp gì?"}</h2>
        <p className="mt-2 max-w-md text-sm text-on-dark-muted">Mô tả triệu chứng để được gợi ý khoa, hỏi về BHYT và quy trình khám, hoặc đặt lịch ngay trong cuộc trò chuyện.</p>
      </section>
      {suggestions.length > 0 && (
        <ul aria-label="Câu hỏi gợi ý" className="grid gap-3 sm:grid-cols-2">
          {suggestions.map((suggestion) => (
            <li key={suggestion}>
              <button
                type="button"
                disabled={disabled}
                onClick={() => onPick(suggestion)}
                className="group flex h-full min-h-14 w-full items-center justify-between gap-3 rounded-md border border-line bg-surface px-4 py-3 text-left text-sm font-medium shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-0.5 hover:border-primary-400 hover:shadow-md"
              >
                {suggestion}
                <ArrowUpRight aria-hidden className="size-4 shrink-0 text-ink-muted transition-[transform,color] group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary-600" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="flex items-start gap-2 text-13 text-ink-muted">
        <ShieldAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-danger" />
        Đau ngực dữ dội, khó thở, yếu liệt nửa người, chảy máu nhiều: gọi {EMERGENCY_TEXT} ngay, đừng chờ trợ lý trả lời.
      </p>
    </div>
  );
}

interface ChatRoomProps {
  initial?: Conversation;
  conversationId: string | null;
  question: string | null;
  onConversation: (id: string) => void;
  onNew: () => void;
  onHistory: () => void;
}

function ChatRoom({ initial, conversationId, question, onConversation, onNew, onHistory }: ChatRoomProps) {
  const { me, isLoading: meLoading } = useMe();
  const status = useQuery({ queryKey: CHAT_STATUS_KEY, queryFn: ({ signal }) => api.get("/chat/status", { signal }) });
  const chat = useChat({ initial, onConversation });
  const [declined, setDeclined] = useState(() => typeof window !== "undefined" && sessionStorage.getItem(DECLINED_KEY) === "1");
  /** Đang mở hộp hỏi đồng ý; `text` là tin chờ gửi sau khi chọn. */
  const [consent, setConsent] = useState<{ text: string | null } | null>(null);
  const [draft, setDraft] = useState({ key: 0, text: "" });
  const { turns, streaming, locked } = chat;

  const mustAsk = me?.role === "patient" && status.data?.needs_consent === true;

  function ask(text: string, action: ChatAction | null = null) {
    if (!action && mustAsk && !declined) {
      setConsent({ text });
      return;
    }
    stick.current = true;
    chat.send(text, action);
  }

  // Theo câu trả lời khi người đọc đang ở cuối trang; họ kéo lên đọc lại thì để yên.
  const stick = useRef(true);
  useEffect(() => {
    let lastY = window.scrollY;
    const onScroll = () => {
      const { scrollHeight } = document.documentElement;
      if (scrollHeight - window.scrollY - window.innerHeight < STICK_DISTANCE) stick.current = true;
      // Chỉ thôi bám khi người đọc kéo lên. Câu trả lời dài thêm nhanh hơn sự kiện cuộn cũng làm trang cách xa đáy.
      else if (window.scrollY < lastY) stick.current = false;
      lastY = window.scrollY;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  // Cảnh báo cấp cứu phải nằm trọn trong tầm mắt, không bị câu trả lời phía dưới đẩy lên khỏi màn hình.
  const shownEmergency = useRef<string | null>(null);
  useEffect(() => {
    const last = turns.at(-1);
    if (last?.answer.emergency) {
      if (shownEmergency.current === last.key) return;
      shownEmergency.current = last.key;
      Array.from(document.querySelectorAll('[data-testid="ai-emergency"]')).at(-1)?.scrollIntoView({ block: "start" });
      return;
    }
    if (turns.length > 0 && stick.current) window.scrollTo({ top: document.documentElement.scrollHeight });
  }, [turns]);

  // Câu hỏi mang từ trang khác (?q=): chờ biết phiên và chế độ rồi mới gửi, đúng một lần.
  const ready = !meLoading && !status.isPending;
  const asked = useRef(false);
  useEffect(() => {
    if (!question || !ready || asked.current) return;
    const timer = setTimeout(() => {
      asked.current = true;
      window.history.replaceState(null, "", "/tro-ly");
      ask(question.slice(0, MESSAGE_MAX));
    }, 0);
    return () => clearTimeout(timer);
  });

  const lastAnswer = turns.at(-1)?.answer;
  const engine = turns.findLast(({ answer }) => answer.engine !== null)?.answer.engine ?? status.data?.engine ?? null;
  const guestBlocked = me === null && status.data?.guest_allowed === false;
  const suggestions = status.data?.suggestions ?? [];

  return (
    <div className="mx-auto flex w-full max-w-200 flex-1 flex-col px-4 pt-4 md:px-6 lg:pt-7">
      <Header engine={engine} status={status.data} onHistory={onHistory} onEnableClaude={mustAsk && declined ? () => setConsent({ text: null }) : null} />
      <div className="flex-1 py-6">
        {guestBlocked ? (
          <section aria-labelledby="chat-login" className="mx-auto max-w-md rounded-lg border border-line bg-surface p-6 shadow-md sm:p-8">
            <h2 id="chat-login" className="mb-1 text-xl font-semibold">
              Đăng nhập để trò chuyện
            </h2>
            <p className="mb-5 text-sm text-ink-muted">Trợ lý hiện chỉ phục vụ tài khoản đã đăng nhập.</p>
            <LoginForm onSuccess={() => undefined} />
          </section>
        ) : turns.length === 0 ? (
          <Welcome name={me?.full_name.trim().split(/\s+/).at(-1) ?? null} suggestions={suggestions} disabled={streaming || !ready} onPick={(text) => ask(text)} />
        ) : (
          <MessageList
            turns={turns}
            onRetry={chat.retry}
            context={{ conversationId, busy: streaming, locked, triageOpen: chat.triageOpen, send: ask, onSignedIn: chat.continueAfterLogin }}
          />
        )}
        {locked && lastAnswer?.state !== "streaming" && (
          <Alert
            tone="danger"
            className="mt-6"
            data-testid="chat-locked"
            action={
              <Button size="sm" variant="secondary" onClick={onNew}>
                Mở cuộc trò chuyện mới
              </Button>
            }
          >
            Cuộc trò chuyện này có dấu hiệu khẩn cấp nên không đặt lịch ở đây được. Bạn vẫn hỏi tiếp được.
          </Alert>
        )}
        {/* Đọc trọn câu trả lời khi đã xong, thay vì đọc từng mẩu đang chảy. */}
        <p role="status" className="sr-only">
          {lastAnswer?.state === "done" && !lastAnswer.emergency ? lastAnswer.text : ""}
        </p>
      </div>
      {!guestBlocked && (
        <Composer key={draft.key} initialText={draft.text} streaming={streaming} onSend={(text) => ask(text)} onStop={chat.stop} suggestions={turns.length > 0 ? suggestions : []} />
      )}
      <ConsentDialog
        open={consent !== null}
        onDismiss={() => {
          // Chưa chọn thì trả tin lại ô nhập để không mất công gõ.
          if (consent?.text) setDraft({ key: draft.key + 1, text: consent.text });
          setConsent(null);
        }}
        onDecided={(accepted) => {
          if (accepted) sessionStorage.removeItem(DECLINED_KEY);
          else sessionStorage.setItem(DECLINED_KEY, "1");
          setDeclined(!accepted);
          const text = consent?.text;
          setConsent(null);
          if (text) chat.send(text);
        }}
      />
    </div>
  );
}

function LoadedRoom({ id, ...room }: Omit<ChatRoomProps, "initial" | "question"> & { id: string }) {
  const { data, error, refetch, isFetching } = useQuery({
    queryKey: conversationKey(id),
    queryFn: ({ signal }) => api.get("/chat/conversations/{conversation_id}", { params: { conversation_id: id }, signal }),
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  // Giữ bản đã tải: đăng nhập giữa chừng xóa bộ nhớ đệm nhưng không được làm mất khung chat đang mở.
  const [loaded, setLoaded] = useState<Conversation | null>(null);
  if (data && !loaded) setLoaded(data);
  if (loaded) return <ChatRoom {...room} initial={loaded} question={null} />;
  if (error) {
    return (
      <ErrorState
        error={error}
        onRetry={() => void refetch()}
        retrying={isFetching}
        className="py-24"
        description={undefined}
        action={<Button onClick={room.onNew}>Cuộc trò chuyện mới</Button>}
      />
    );
  }
  return (
    <LoadingRegion label="Đang tải cuộc trò chuyện" className="mx-auto flex w-full max-w-200 flex-col gap-6 px-4 pt-7 md:px-6">
      <Skeleton className="h-19 rounded-lg" />
      <Skeleton className="ml-auto h-16 w-2/3 rounded-lg" />
      <Skeleton className="h-28 w-5/6 rounded-lg" />
      <Skeleton className="h-48 rounded-lg" />
    </LoadingRegion>
  );
}

export function ChatPage() {
  const router = useRouter();
  const params = useSearchParams();
  const urlId = params.get("c");
  const { me } = useMe();
  // `key` chỉ đổi khi mở hội thoại khác. Hội thoại mới nhận id giữa chừng thì vẫn là phòng đang mở.
  const [room, setRoom] = useState({ key: 0, id: urlId, loadId: urlId, question: urlId ? null : params.get("q") });
  const [seenId, setSeenId] = useState(urlId);
  const [historyOpen, setHistoryOpen] = useState(false);

  const openRoom = (id: string | null) => setRoom((old) => ({ key: old.key + 1, id, loadId: id, question: null }));
  if (urlId !== seenId) {
    setSeenId(urlId);
    if (urlId !== room.id) openRoom(urlId);
  }

  if (me && me.role !== "patient") return <StaffNotice homePath={me.home_path} />;

  const startNew = () => {
    openRoom(null);
    router.push("/tro-ly");
    window.scrollTo({ top: 0 });
  };
  const shared = {
    conversationId: room.id,
    onNew: startNew,
    onHistory: () => setHistoryOpen(true),
    onConversation: (id: string) => {
      setRoom((old) => ({ ...old, id }));
      window.history.replaceState(null, "", `/tro-ly?c=${encodeURIComponent(id)}`);
    },
  };
  const history = { currentId: room.id, isGuest: me === null, onNew: startNew };
  return (
    <div className="flex flex-1 flex-col lg:grid lg:grid-cols-[18.75rem_minmax(0,1fr)]">
      <aside aria-label="Lịch sử trò chuyện" className="sticky top-17 hidden h-[calc(100dvh-4.25rem)] self-start overflow-y-auto border-r border-line bg-surface lg:block">
        <History {...history} />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        {room.loadId ? <LoadedRoom key={room.key} id={room.loadId} {...shared} /> : <ChatRoom key={room.key} question={room.question} {...shared} />}
      </div>
      <Drawer open={historyOpen} onOpenChange={setHistoryOpen} title="Lịch sử trò chuyện" side="left">
        <History {...history} onNavigate={() => setHistoryOpen(false)} />
      </Drawer>
    </div>
  );
}
