import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { AiFab } from "./ai-fab";
import { EmergencyBar } from "./emergency-bar";
import { Footer } from "./footer";
import { MobileTabBar } from "./mobile-tab-bar";
import { MAIN_ID, SkipLink } from "./skip-link";
import { TopNav } from "./top-nav";

interface PublicShellProps {
  children: ReactNode;
  /** Trang đặt lịch và chat tắt bớt: không chân trang, không nút nổi, không tab đáy (đã có thanh hành động). */
  footer?: boolean;
  fab?: boolean;
  tabBar?: boolean;
  mainClassName?: string;
}

/** Khung trang công khai, đặt lịch và chat. Trang tự lo `container-page` để dải nền chạy hết bề ngang. */
export function PublicShell({ children, footer = true, fab = true, tabBar = true, mainClassName }: PublicShellProps) {
  return (
    <div className={cn("flex min-h-dvh flex-col", tabBar && "pb-[calc(4rem+env(safe-area-inset-bottom))] md:pb-0")}>
      <SkipLink />
      <EmergencyBar />
      <TopNav />
      <main id={MAIN_ID} tabIndex={-1} className={cn("flex-1 outline-none", mainClassName)}>
        {children}
      </main>
      {footer && <Footer />}
      {fab && <AiFab />}
      {tabBar && <MobileTabBar />}
    </div>
  );
}
