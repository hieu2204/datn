"use client";

import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";
import { api } from "@/lib/api/client";
import { isApiError } from "@/lib/api/error";
import { createDraftSaver, type DraftSaver } from "@/lib/draft-saver";
import { getServerNow } from "@/lib/server-clock";
import { ME_KEY } from "@/lib/session";
import { STAFF_KEY } from "./queries";

/* Nháp ghi chú khám sống cùng QueryClient, tức là tới khi tải lại trang hoặc đóng thẻ. */
const savers = new WeakMap<QueryClient, DraftSaver>();

function saverOf(client: QueryClient): DraftSaver {
  let saver = savers.get(client);
  if (!saver) {
    saver = createDraftSaver({
      now: () => getServerNow() ?? Date.now(),
      save: async (code, text) => {
        try {
          await api.put("/staff/appointments/{code}/note", { params: { code }, body: { doctor_note: text } });
        } catch (error) {
          if (isApiError(error, "UNAUTHENTICATED", "SESSION_EXPIRED")) void client.invalidateQueries({ queryKey: ME_KEY });
          throw error;
        }
        // Chỉ đánh dấu cũ: tải lại sau mỗi lượt tự lưu thì quá nhiều yêu cầu.
        void client.invalidateQueries({ queryKey: STAFF_KEY, refetchType: "none" });
      },
    });
    savers.set(client, saver);
  }
  return saver;
}

export const useNoteSaver = () => saverOf(useQueryClient());

export function useNoteDraft(code: string) {
  const saver = useNoteSaver();
  return useSyncExternalStore(
    saver.subscribe,
    () => saver.get(code),
    () => undefined,
  );
}

/** `failed`: có ghi chú lưu không được. `unsaved`: tính cả ghi chú đang chờ hoặc đang lưu. */
export function useNoteState() {
  const saver = useNoteSaver();
  const failed = useSyncExternalStore(saver.subscribe, saver.hasFailed, () => false);
  const unsaved = useSyncExternalStore(saver.subscribe, saver.hasUnsaved, () => false);
  return { failed, unsaved };
}
