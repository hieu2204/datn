"use client";

import { useState } from "react";
import { formatDate } from "@/lib/format";
import { Input, type InputProps } from "./input";

interface DateInputProps extends Omit<InputProps, "value" | "defaultValue" | "onChange" | "type"> {
  /** `YYYY-MM-DD`, hoặc chuỗi rỗng khi chưa có hay chưa hợp lệ. */
  value: string;
  onChange: (value: string) => void;
}

/** "12031992" → "12/03/1992" */
function mask(text: string): string {
  const digits = text.replace(/\D/g, "").slice(0, 8);
  return [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4)].filter(Boolean).join("/");
}

function parse(text: string): string {
  const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text);
  if (!match) return "";
  const iso = `${match[3]}-${match[2]}-${match[1]}`;
  const date = new Date(`${iso}T00:00:00Z`);
  // Date tự đẩy 31/02 sang tháng 3 nên phải so ngược lại.
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(iso) ? iso : "";
}

/** Ô gõ ngày dd/mm/yyyy, dùng cho ngày sinh. Chọn ngày khám thì dùng DatePicker. */
export function DateInput({ value, onChange, ...props }: DateInputProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? (value ? formatDate(value) : "");
  return (
    <Input
      inputMode="numeric"
      placeholder="dd/mm/yyyy"
      autoComplete="bday"
      {...props}
      value={shown}
      onChange={(event) => {
        const next = mask(event.target.value);
        setDraft(next);
        onChange(parse(next));
      }}
      onBlur={(event) => {
        if (parse(shown)) setDraft(null);
        props.onBlur?.(event);
      }}
    />
  );
}
