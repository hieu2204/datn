"use client";

import { Check, ChevronDown } from "lucide-react";
import { Select as Primitive } from "radix-ui";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { useFieldProps } from "./field";
import { controlClasses } from "./input";

export interface SelectOption<T extends string = string> {
  value: T;
  label: ReactNode;
  disabled?: boolean;
}

interface SelectProps<T extends string> {
  options: readonly SelectOption<T>[];
  /** undefined hoặc null = chưa chọn. Radix không nhận giá trị rỗng: mục "Tất cả" dùng ví dụ "all". */
  value: T | null | undefined;
  onValueChange: (value: T) => void;
  placeholder?: string;
  disabled?: boolean;
  id?: string;
  name?: string;
  className?: string;
  "aria-label"?: string;
  "data-testid"?: string;
}

export function Select<T extends string>({ options, value, onValueChange, placeholder = "Chọn", disabled, name, className, id, ...rest }: SelectProps<T>) {
  const field = useFieldProps({ id });
  return (
    <Primitive.Root value={value ?? ""} onValueChange={(next) => onValueChange(next as T)} disabled={disabled} name={name}>
      <Primitive.Trigger
        {...rest}
        {...field}
        className={cn(
          controlClasses,
          "flex h-11 w-full min-w-0 items-center justify-between gap-2 px-3.5 text-left data-placeholder:text-ink-muted data-[state=open]:border-primary-600",
          className,
        )}
      >
        <span className="truncate">
          <Primitive.Value placeholder={placeholder} />
        </span>
        <Primitive.Icon asChild>
          <ChevronDown aria-hidden className="size-4 shrink-0 text-ink-muted" />
        </Primitive.Icon>
      </Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content
          position="popper"
          sideOffset={6}
          className="z-60 max-h-80 min-w-(--radix-select-trigger-width) overflow-hidden rounded-md border border-line bg-surface shadow-lg data-[state=open]:animate-pop-in"
        >
          <Primitive.Viewport className="p-1.5">
            {options.map((option) => (
              <Primitive.Item
                key={option.value}
                value={option.value}
                disabled={option.disabled}
                className="flex min-h-11 cursor-pointer items-center justify-between gap-3 rounded-8 px-3 py-2 text-sm text-ink outline-none select-none data-disabled:cursor-not-allowed data-disabled:opacity-50 data-highlighted:bg-primary-50 data-highlighted:text-primary-700 data-[state=checked]:font-semibold lg:min-h-10"
              >
                <Primitive.ItemText>{option.label}</Primitive.ItemText>
                <Primitive.ItemIndicator>
                  <Check aria-hidden className="size-4 text-primary-600" />
                </Primitive.ItemIndicator>
              </Primitive.Item>
            ))}
          </Primitive.Viewport>
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
