"use client";

import { useState, type ComponentProps } from "react";
import { cn } from "@/lib/cn";
import { useFieldProps } from "./field";

interface OtpInputProps extends Omit<ComponentProps<"input">, "value" | "onChange" | "maxLength"> {
  value: string;
  onChange: (value: string) => void;
  /** Gọi khi đã đủ số. */
  onComplete?: (value: string) => void;
  length?: number;
}

/** Mã OTP: một ô nhập thật (dán, tự điền từ email đều chạy) phủ lên các ô vẽ. */
export function OtpInput({ value, onChange, onComplete, length = 6, className, ...props }: OtpInputProps) {
  const field = useFieldProps(props);
  const [focused, setFocused] = useState(false);
  const invalid = field["aria-invalid"];
  return (
    <span className={cn("relative block max-w-88", className)}>
      <span aria-hidden className="grid auto-cols-fr grid-flow-col gap-2 sm:gap-3">
        {Array.from({ length }, (_, index) => (
          <span
            key={index}
            className={cn(
              "flex h-14 items-center justify-center rounded-md border border-line-strong bg-surface text-2xl font-semibold tabular-nums",
              focused && index === Math.min(value.length, length - 1) && "border-primary-600 ring-3 ring-ring/35",
              invalid && "border-danger",
            )}
          >
            {value[index]}
          </span>
        ))}
      </span>
      <input
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="\d*"
        {...props}
        {...field}
        value={value}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onChange={(event) => {
          const next = event.target.value.replace(/\D/g, "").slice(0, length);
          onChange(next);
          if (next.length === length && next !== value) onComplete?.(next);
        }}
        className="absolute inset-0 h-full w-full cursor-text rounded-md opacity-0"
      />
    </span>
  );
}
