"use client";

import { Check, Minus } from "lucide-react";
import { Checkbox as CheckboxPrimitive, RadioGroup as RadioPrimitive, Switch as SwitchPrimitive } from "radix-ui";
import { useId, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { useFieldProps } from "./field";

const labelClasses = "text-sm text-ink peer-disabled:cursor-not-allowed peer-disabled:text-ink-muted";

interface CheckboxProps extends Omit<ComponentProps<typeof CheckboxPrimitive.Root>, "onCheckedChange" | "children"> {
  label: ReactNode;
  description?: ReactNode;
  onCheckedChange?: (checked: boolean) => void;
}

export function Checkbox({ label, description, onCheckedChange, className, id, ...props }: CheckboxProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <span className={cn("flex min-h-11 items-start gap-2.5 py-3 lg:min-h-0 lg:py-1", className)}>
      <CheckboxPrimitive.Root
        {...props}
        id={inputId}
        aria-describedby={description ? `${inputId}-desc` : props["aria-describedby"]}
        onCheckedChange={(checked) => onCheckedChange?.(checked === true)}
        className="peer touch-target mt-px flex size-4.5 shrink-0 items-center justify-center rounded-[5px] border-[1.5px] border-line-strong bg-surface text-on-primary transition-colors hover:border-primary-600 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-danger data-[state=checked]:border-primary-600 data-[state=checked]:bg-primary-600 data-[state=indeterminate]:border-primary-600 data-[state=indeterminate]:bg-primary-600"
      >
        <CheckboxPrimitive.Indicator>
          {props.checked === "indeterminate" ? <Minus aria-hidden className="size-3.5" strokeWidth={3} /> : <Check aria-hidden className="size-3.5" strokeWidth={3} />}
        </CheckboxPrimitive.Indicator>
      </CheckboxPrimitive.Root>
      <span className="min-w-0 flex-1">
        <label htmlFor={inputId} className={cn(labelClasses, "block cursor-pointer")}>
          {label}
        </label>
        {description && (
          <span id={`${inputId}-desc`} className="mt-0.5 block text-13 text-ink-muted">
            {description}
          </span>
        )}
      </span>
    </span>
  );
}

export interface RadioOption<T extends string = string> {
  value: T;
  label: ReactNode;
  description?: ReactNode;
  disabled?: boolean;
}

interface RadioGroupProps<T extends string> {
  options: readonly RadioOption<T>[];
  value: T | null | undefined;
  onValueChange: (value: T) => void;
  "aria-label"?: string;
  "aria-labelledby"?: string;
  /** `card`: mỗi lựa chọn là một thẻ có viền, dùng cho chọn người khám. */
  appearance?: "plain" | "card";
  orientation?: "vertical" | "horizontal";
  className?: string;
}

export function RadioGroup<T extends string>({ options, value, onValueChange, appearance = "plain", orientation = "vertical", className, ...aria }: RadioGroupProps<T>) {
  const baseId = useId();
  const field = useFieldProps({});
  return (
    <RadioPrimitive.Root
      {...aria}
      {...field}
      value={value ?? null}
      onValueChange={(next) => onValueChange(next as T)}
      orientation={orientation}
      className={cn(orientation === "horizontal" ? "flex flex-wrap gap-x-6 gap-y-1" : "flex flex-col", appearance === "card" && "gap-3", className)}
    >
      {options.map((option) => {
        const id = `${baseId}-${option.value}`;
        return (
          <label
            key={option.value}
            htmlFor={id}
            className={cn(
              "flex cursor-pointer items-start gap-3 has-disabled:cursor-not-allowed has-disabled:opacity-60",
              appearance === "plain" && "min-h-11 py-3 lg:min-h-0 lg:py-1.5",
              appearance === "card" &&
                "rounded-md border border-line bg-surface p-4 transition-[border-color,background-color,box-shadow] hover:border-primary-400 has-data-[state=checked]:border-primary-600 has-data-[state=checked]:bg-primary-50 has-data-[state=checked]:shadow-xs",
            )}
          >
            <RadioPrimitive.Item
              id={id}
              value={option.value}
              disabled={option.disabled}
              className="mt-px flex size-4.5 shrink-0 items-center justify-center rounded-full border-[1.5px] border-line-strong bg-surface data-[state=checked]:border-primary-600"
            >
              <RadioPrimitive.Indicator className="size-2.5 rounded-full bg-primary-600" />
            </RadioPrimitive.Item>
            <span className="min-w-0 flex-1">
              <span className={cn("block text-sm text-ink", appearance === "card" && "font-semibold")}>{option.label}</span>
              {option.description && <span className="mt-0.5 block text-13 text-ink-muted">{option.description}</span>}
            </span>
          </label>
        );
      })}
    </RadioPrimitive.Root>
  );
}

interface SwitchProps extends Omit<ComponentProps<typeof SwitchPrimitive.Root>, "children"> {
  label: ReactNode;
  description?: ReactNode;
}

/** Nhãn bên trái, công tắc bên phải như trang cài đặt. */
export function Switch({ label, description, className, id, ...props }: SwitchProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <span className={cn("flex min-h-11 items-center justify-between gap-4", className)}>
      <span className="min-w-0">
        <label htmlFor={inputId} className="block cursor-pointer text-sm font-medium text-ink">
          {label}
        </label>
        {description && (
          <span id={`${inputId}-desc`} className="block text-13 text-ink-muted">
            {description}
          </span>
        )}
      </span>
      <SwitchPrimitive.Root
        {...props}
        id={inputId}
        aria-describedby={description ? `${inputId}-desc` : props["aria-describedby"]}
        className="touch-target h-6 w-11 shrink-0 rounded-full bg-line-strong transition-colors disabled:opacity-50 data-[state=checked]:bg-primary-600"
      >
        <SwitchPrimitive.Thumb className="block size-5 translate-x-0.5 rounded-full bg-surface shadow-sm transition-transform data-[state=checked]:translate-x-5.5" />
      </SwitchPrimitive.Root>
    </span>
  );
}
