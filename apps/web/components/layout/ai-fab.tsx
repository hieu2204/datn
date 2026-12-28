"use client";

import { MessageCircle } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSyncExternalStore } from "react";
import { cn } from "@/lib/cn";

function subscribeScroll(notify: () => void) {
  window.addEventListener("scroll", notify, { passive: true });
  return () => window.removeEventListener("scroll", notify);
}

/**
 * Nút nổi mở trợ lý; mobile đã có tab Trợ lý nên ẩn. Ở trang bác sĩ, cột phải là giờ khám và nút Đặt lịch
 * nên nút thu về biểu tượng, rê chuột hoặc Tab tới thì mở ra. Ở trang chủ, nút chỉ hiện sau khi cuộn qua banner
 * để không đè lên ô tìm lịch khám.
 */
export function AiFab() {
  const pathname = usePathname();
  const compact = pathname.startsWith("/bac-si");
  const scrolled = useSyncExternalStore(subscribeScroll, () => window.scrollY > 320, () => false);
  if (pathname === "/" && !scrolled) return null;
  return (
    <aside aria-label="Trợ lý AI" className={cn("fixed bottom-6 z-30 hidden md:block", compact ? "right-3" : "right-6")}>
      <Link
        href="/tro-ly"
        className={cn(
          "group inline-flex items-center rounded-full bg-primary-600 font-semibold text-on-primary shadow-lg transition-[background-color,transform] hover:-translate-y-0.5 hover:bg-primary-700",
          compact ? "h-12 px-3.25" : "h-13 gap-2.5 px-5",
        )}
      >
        <MessageCircle aria-hidden className="size-5.5 shrink-0" />
        <span className={cn(compact && "max-w-0 overflow-hidden whitespace-nowrap transition-[max-width,margin] group-hover:ml-2.5 group-hover:max-w-40 group-focus-visible:ml-2.5 group-focus-visible:max-w-40")}>
          Hỏi An Tâm AI
        </span>
      </Link>
    </aside>
  );
}
