"use client";

import { CircleAlert } from "lucide-react";
import { createContext, useContext, useId, type ReactNode } from "react";
import { cn } from "@/lib/cn";

interface FieldContextValue {
  id: string;
  labelId: string;
  describedBy: string | undefined;
  invalid: boolean;
  required: boolean;
}

const FieldContext = createContext<FieldContextValue | null>(null);

/** id của nhãn, cho nút bấm cần đọc cả nhãn lẫn giá trị (DatePicker). */
export const useFieldLabelId = () => useContext(FieldContext)?.labelId;

/** Thuộc tính id và aria mà ô nhập bên trong <Field> tự nhận; thuộc tính truyền thẳng được ưu tiên. */
export function useFieldProps(own: { id?: string; "aria-describedby"?: string; "aria-invalid"?: unknown; required?: boolean }) {
  const field = useContext(FieldContext);
  const describedBy = [field?.describedBy, own["aria-describedby"]].filter(Boolean).join(" ") || undefined;
  return {
    id: own.id ?? field?.id,
    "aria-describedby": describedBy,
    "aria-invalid": Boolean(own["aria-invalid"] ?? field?.invalid) || undefined,
    "aria-required": (own.required ?? field?.required) || undefined,
  };
}

interface FieldProps {
  label: ReactNode;
  children: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  required?: boolean;
  /** Phần bên phải nhãn, ví dụ liên kết "Quên mật khẩu?". */
  action?: ReactNode;
  hideLabel?: boolean;
  className?: string;
}

/** Nhãn + ô nhập + gợi ý + lỗi, nối sẵn id và aria. Đặt đúng một ô nhập bên trong. */
export function Field({ label, children, hint, error, required = false, action, hideLabel = false, className }: FieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [error && errorId, hint && hintId].filter(Boolean).join(" ") || undefined;
  return (
    <FieldContext value={{ id, labelId: `${id}-label`, describedBy, invalid: Boolean(error), required }}>
      <div className={cn("flex min-w-0 flex-col gap-1.5", className)}>
        <div className={cn("flex items-baseline justify-between gap-3", hideLabel && !action && "sr-only")}>
          <label id={`${id}-label`} htmlFor={id} className={cn("text-sm font-medium text-ink-muted", hideLabel && "sr-only")}>
            {label}
            {required && (
              <span aria-hidden className="ml-0.5 text-danger">
                *
              </span>
            )}
          </label>
          {action}
        </div>
        {children}
        {error && (
          <p id={errorId} role="alert" className="flex items-start gap-1.5 text-13 text-danger">
            <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
            {error}
          </p>
        )}
        {hint && (
          <p id={hintId} className="text-13 text-ink-muted">
            {hint}
          </p>
        )}
      </div>
    </FieldContext>
  );
}
