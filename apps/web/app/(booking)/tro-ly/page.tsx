import type { Metadata } from "next";
import { Suspense } from "react";
import { PublicShell } from "@/components/layout/public-shell";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ChatPage } from "@/features/chat/chat-page";

export const metadata: Metadata = { title: "Trợ lý An Tâm AI" };

export default function AssistantPage() {
  return (
    <PublicShell footer={false} fab={false} tabBar={false} mainClassName="flex flex-col">
      <Suspense
        fallback={
          <LoadingRegion className="mx-auto flex w-full max-w-200 flex-col gap-6 px-4 py-7">
            <Skeleton className="h-19 rounded-lg" />
            <Skeleton className="h-60 rounded-lg" />
          </LoadingRegion>
        }
      >
        <ChatPage />
      </Suspense>
    </PublicShell>
  );
}
