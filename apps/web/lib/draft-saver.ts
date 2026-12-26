/*
  Tự lưu nháp theo từng khóa, không phụ thuộc React: chuyển trang thì bản nháp và lượt lưu đang chạy vẫn còn.
  Chỉ giữ trong bộ nhớ. Nội dung là ghi chú khám nên không được ghi vào localStorage hay URL.
*/
export type DraftStatus = "waiting" | "saving" | "saved" | "error";

export interface Draft {
  text: string;
  status: DraftStatus;
  /** Mốc ms của lần lưu được gần nhất. */
  savedAt: number | null;
}

interface Entry {
  draft: Draft;
  timer: ReturnType<typeof setTimeout> | null;
  running: Promise<boolean> | null;
}

interface DraftSaverOptions {
  save: (key: string, text: string) => Promise<unknown>;
  now?: () => number;
  delayMs?: number;
}

export type DraftSaver = ReturnType<typeof createDraftSaver>;

export function createDraftSaver({ save, now = Date.now, delayMs = 2_000 }: DraftSaverOptions) {
  const entries = new Map<string, Entry>();
  const listeners = new Set<() => void>();
  let owner: string | null = null;

  function update(entry: Entry, patch: Partial<Draft>) {
    entry.draft = { ...entry.draft, ...patch };
    listeners.forEach((listener) => listener());
  }

  function stopTimer(entry: Entry) {
    if (entry.timer) clearTimeout(entry.timer);
    entry.timer = null;
  }

  async function run(key: string, entry: Entry): Promise<boolean> {
    // Gõ tiếp trong lúc đang lưu thì lưu thêm một lượt, không bao giờ có hai lượt chạy song song.
    for (;;) {
      const { text } = entry.draft;
      update(entry, { status: "saving" });
      try {
        await save(key, text);
      } catch {
        update(entry, { status: "error" });
        return false;
      }
      if (entry.draft.text === text) {
        update(entry, { status: "saved", savedAt: now() });
        return true;
      }
    }
  }

  function flushOne(key: string, entry: Entry): Promise<boolean> {
    stopTimer(entry);
    if (entry.running) return entry.running;
    if (entry.draft.status === "saved") return Promise.resolve(true);
    entry.running = run(key, entry).finally(() => {
      entry.running = null;
    });
    return entry.running;
  }

  function clear() {
    entries.forEach(stopTimer);
    entries.clear();
    listeners.forEach((listener) => listener());
  }

  return {
    get: (key: string): Draft | undefined => entries.get(key)?.draft,

    edit(key: string, text: string) {
      let entry = entries.get(key);
      if (!entry) {
        entry = { draft: { text, status: "waiting", savedAt: null }, timer: null, running: null };
        entries.set(key, entry);
      }
      const current = entry;
      update(current, { text, status: current.running ? "saving" : "waiting" });
      // Hẹn từ lần gõ đầu, không dời theo từng phím: gõ liền một mạch vẫn được lưu đều.
      if (!current.running) current.timer ??= setTimeout(() => void flushOne(key, current), delayMs);
    },

    /** Lưu ngay. Trả về true khi mọi bản nháp được hỏi đã nằm ở máy chủ. */
    async flush(key?: string): Promise<boolean> {
      const wanted = [...entries].filter(([name]) => key === undefined || name === key);
      const results = await Promise.all(wanted.map(([name, entry]) => flushOne(name, entry)));
      return results.every(Boolean);
    },

    /** Dừng hẹn giờ và chờ lượt đang lưu xong, trước khi gửi chính nội dung này bằng đường khác. */
    async settle(key: string) {
      const entry = entries.get(key);
      if (!entry) return;
      stopTimer(entry);
      await entry.running;
    },

    discard(key: string) {
      const entry = entries.get(key);
      if (!entry) return;
      stopTimer(entry);
      entries.delete(key);
      listeners.forEach((listener) => listener());
    },

    clear,

    /** Người khác đăng nhập trên cùng thẻ trình duyệt thì bỏ nháp của người trước. */
    claim(nextOwner: string) {
      if (owner !== null && owner !== nextOwner) clear();
      owner = nextOwner;
    },

    hasUnsaved: () => [...entries.values()].some(({ draft }) => draft.status !== "saved"),
    hasFailed: () => [...entries.values()].some(({ draft }) => draft.status === "error"),

    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}
