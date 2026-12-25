import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

/** Dấu An Tâm: trái tim ghép từ hai bàn tay, giữa là chữ thập bo tròn. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <span aria-hidden className={cn("inline-flex size-8 shrink-0 items-center justify-center rounded-8 bg-primary-600 text-on-dark", className)}>
      <svg viewBox="0 0 24 24" className="size-[68%]" strokeLinecap="round">
        <path
          fill="currentColor"
          d="M7.4 3.2C4.4 3.2 2 5.6 2 8.7c0 5.4 5.7 9 9.3 11.8a1.15 1.15 0 0 0 1.4 0C16.3 17.7 22 14.1 22 8.7c0-3.1-2.4-5.5-5.4-5.5-1.8 0-3.5.9-4.6 2.3-1.1-1.4-2.8-2.3-4.6-2.3Z"
        />
        <path className="stroke-primary-600" strokeWidth="5.6" d="M8.9 10.5h6.2M12 10.5v3.6" />
        <path className="stroke-primary-600" strokeWidth="3.4" d="M12 3v7" />
      </svg>
    </span>
  );
}

interface LogoProps {
  href?: string;
  /** Dòng nhỏ dưới tên, ví dụ vai trò ở khung nhân viên. */
  subtitle?: ReactNode;
  className?: string;
}

export function Logo({ href = "/", subtitle, className }: LogoProps) {
  return (
    <Link href={href} className={cn("flex shrink-0 items-center gap-2.5 rounded-8 whitespace-nowrap", className)}>
      <LogoMark />
      <span>
        <span className="block text-lg leading-6 font-semibold">Bệnh viện An Tâm</span>
        {subtitle && <span className="block text-13 opacity-85">{subtitle}</span>}
      </span>
    </Link>
  );
}

/** Dấu trợ lý AI: bong bóng chat có ngôi sao. */
export function AiMark({ className }: { className?: string }) {
  return (
    <span aria-hidden className={cn("inline-flex size-8 shrink-0 items-center justify-center rounded-8 bg-primary-600 text-on-dark", className)}>
      <svg viewBox="0 0 24 24" className="size-[62%]" fill="currentColor">
        <path
          fillRule="evenodd"
          d="M5 3h14a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3h-7.5l-4.2 3.5a.8.8 0 0 1-1.3-.6V18H5a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Zm7 3.5-1.1 2.9L8 10.5l2.9 1.1L12 14.5l1.1-2.9 2.9-1.1-2.9-1.1Z"
        />
      </svg>
    </span>
  );
}
