import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

/** Khối nội dung chính của một bước: phẳng trên mobile như Figma, thành thẻ từ 1024px. */
export function StepCard({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("min-w-0 animate-fade-in lg:rounded-lg lg:border lg:border-line lg:bg-surface lg:p-7 lg:shadow-sm", className)}>{children}</div>;
}

/** Hàng nút cuối bước: ghim đáy màn hình trên mobile, nằm cuối thẻ trên desktop. */
export function ActionBar({ back, children, className }: { back?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "fixed inset-x-0 bottom-0 z-30 flex items-center gap-3 border-t border-line bg-surface px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] shadow-lg md:px-8",
        "lg:static lg:mt-7 lg:justify-between lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none",
        className,
      )}
    >
      {back}
      {children}
    </div>
  );
}
