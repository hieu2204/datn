"use client";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { isApiError } from "@/lib/api/error";
import { ME_KEY } from "@/lib/session";

const MAX_RETRIES = 2;

function createQueryClient() {
  // Phiên hết hạn ở bất kỳ yêu cầu nào: hỏi lại /me để giao diện biết người dùng đã thành khách.
  const onError = (error: unknown) => {
    if (isApiError(error, "UNAUTHENTICATED", "SESSION_EXPIRED")) void client.invalidateQueries({ queryKey: ME_KEY });
  };
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // 4xx là câu trả lời dứt khoát, chỉ thử lại lỗi mạng và 5xx.
        retry: (count, error) => count < MAX_RETRIES && !(isApiError(error) && error.status >= 400 && error.status < 500),
      },
      mutations: { retry: false },
    },
  });
  return client;
}

export function QueryProvider({ children }: { children: ReactNode }) {
  const [client] = useState(createQueryClient);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
