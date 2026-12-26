"use client";

import { cn } from "@/lib/cn";
import { useMe } from "@/lib/session";
import { AffectedNotice } from "./affected-notice";
import { NextVisitCard } from "./next-visit";
import { useAppointments } from "./queries";

/** Lời chào và lịch gần nhất trên trang chủ; khách hoặc người chưa có lịch thì không hiện gì. */
export function UpcomingBand({ className }: { className?: string }) {
  const { me } = useMe();
  const { data } = useAppointments("upcoming");
  const items = data?.items ?? [];
  const next = items.find((item) => !item.needs_action_reason);
  if (!me || items.length === 0) return null;
  return (
    <div className={cn("bg-surface", className)}>
      <div className="container-page py-5 md:pt-2 md:pb-10">
        <p className="mb-4">
          <span className="block text-sm text-ink-muted">Xin chào,</span>
          <span className="block text-2xl font-bold">{me.full_name}</span>
        </p>
        <div className="flex flex-col gap-4">
          {items.map((item) => (
            <AffectedNotice key={item.code} appointment={item} named />
          ))}
          {next && <NextVisitCard appointment={next} />}
        </div>
      </div>
    </div>
  );
}
