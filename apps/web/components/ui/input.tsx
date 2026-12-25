"use client";

import { Search } from "lucide-react";
import { useState, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { useFieldProps } from "./field";

/** Vỏ chung của ô nhập, ô chọn và ô ngày. */
export const controlClasses = [
  "rounded-md border border-line-strong bg-surface text-base text-ink lg:text-sm",
  "transition-[border-color,box-shadow] duration-150 hover:border-primary-600",
  "focus-visible:border-primary-600 focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/35",
  "aria-invalid:border-danger aria-invalid:focus-visible:ring-danger/25",
  "disabled:cursor-not-allowed disabled:border-line disabled:bg-muted disabled:text-ink-muted",
].join(" ");

export interface InputProps extends ComponentProps<"input"> {
  /** Icon lucide đặt đầu ô. */
  icon?: ReactNode;
  /** Nút hoặc chữ đặt cuối ô. */
  trailing?: ReactNode;
}

export function Input({ icon, trailing, className, required, ...props }: InputProps) {
  const field = useFieldProps({ ...props, required });
  const input = (
    <input
      {...props}
      {...field}
      className={cn(
        controlClasses,
        "h-11 w-full min-w-0 px-3.5 placeholder:text-ink-muted",
        icon && "pl-10.5",
        trailing && "pr-14",
        className,
      )}
    />
  );
  if (!icon && !trailing) return input;
  return (
    <span className="relative block w-full">
      {icon && (
        <span aria-hidden className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-ink-muted [&_svg]:size-4.5">
          {icon}
        </span>
      )}
      {input}
      {trailing && <span className="absolute inset-y-0 right-1.5 flex items-center">{trailing}</span>}
    </span>
  );
}

export function SearchInput(props: Omit<InputProps, "icon" | "type">) {
  return <Input type="search" icon={<Search />} autoComplete="off" enterKeyHint="search" {...props} />;
}

export function PasswordInput(props: Omit<InputProps, "type" | "trailing">) {
  const [visible, setVisible] = useState(false);
  return (
    <Input
      autoComplete="current-password"
      {...props}
      type={visible ? "text" : "password"}
      trailing={
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-pressed={visible}
          aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
          className="touch-target rounded-8 px-2.5 py-1 text-sm font-medium text-ink hover:text-primary-700"
        >
          {visible ? "Ẩn" : "Hiện"}
        </button>
      }
    />
  );
}

export function Textarea({ className, required, ...props }: ComponentProps<"textarea">) {
  const field = useFieldProps({ ...props, required });
  return (
    <textarea
      rows={4}
      {...props}
      {...field}
      className={cn(controlClasses, "min-h-24 w-full resize-y px-3.5 py-2.5 placeholder:text-ink-muted", className)}
    />
  );
}
