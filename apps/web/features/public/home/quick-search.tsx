"use client";

import { ArrowRight, Calendar, Clock, MessageCircle, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { Department } from "@/lib/api/types";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { AskAiForm } from "./ask-ai-form";

const ALL = "all";
// Từ 1024px ô nhập bỏ viền, chia nhau bằng vạch dọc như bản vẽ.
const flatControl = "lg:border-transparent lg:px-0 lg:text-base lg:font-semibold lg:hover:border-transparent";

interface QuickSearchProps {
  departments: readonly Pick<Department, "id" | "name">[];
  /** null khi chưa đọc được giờ máy chủ: ô ngày tắt, các ô khác vẫn dùng được. */
  dates: { today: string; max: string } | null;
  holdMinutes: number | null;
}

function BookingSearch({ departments, dates }: Omit<QuickSearchProps, "holdMinutes">) {
  const router = useRouter();
  const [departmentId, setDepartmentId] = useState(ALL);
  const [name, setName] = useState("");
  const [date, setDate] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const params = new URLSearchParams();
    if (departmentId !== ALL) params.set("khoa", departmentId);
    if (name.trim()) params.set("q", name.trim());
    if (date) params.set("ngay", date);
    router.push(params.size ? `/bac-si?${params}` : "/bac-si");
  }

  return (
    <form role="search" aria-label="Tìm lịch khám" onSubmit={submit} className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_1fr_auto] lg:items-end lg:gap-0">
      <Field label="Chuyên khoa" className="lg:border-r lg:border-line lg:pr-6">
        <Select
          value={departmentId}
          onValueChange={setDepartmentId}
          options={[{ value: ALL, label: "Tất cả chuyên khoa" }, ...departments.map(({ id, name: label }) => ({ value: id, label }))]}
          className={flatControl}
        />
      </Field>
      <Field label="Bác sĩ" className="lg:border-r lg:border-line lg:px-6">
        <Input
          type="search"
          value={name}
          maxLength={100}
          autoComplete="off"
          placeholder="Tìm theo tên bác sĩ"
          trailing={<Search aria-hidden className="mr-2 size-4.5 text-ink-muted" />}
          onChange={(event) => setName(event.target.value)}
          className={flatControl}
        />
      </Field>
      <Field label="Ngày khám" className="sm:max-lg:col-span-2 lg:px-6">
        <DatePicker value={date} onChange={setDate} today={dates?.today ?? ""} min={dates?.today} max={dates?.max} disabled={!dates} className={flatControl} />
      </Field>
      <Button type="submit" size="lg" className="group sm:max-lg:col-span-2 lg:h-14 lg:px-9">
        Tìm lịch khám
        <ArrowRight aria-hidden className="transition-transform group-hover:translate-x-1" />
      </Button>
    </form>
  );
}

/** Thẻ nổi đè lên ảnh đầu trang: tìm lịch hoặc hỏi trợ lý. */
export function QuickSearch({ departments, dates, holdMinutes }: QuickSearchProps) {
  const [tab, setTab] = useState<"dat-lich" | "tro-ly">("dat-lich");
  return (
    <div className="relative rounded-lg border border-line bg-surface px-5 pt-1 pb-6 shadow-lg lg:px-8 lg:pb-8">
      <Tabs
        aria-label="Cách tìm lịch khám"
        value={tab}
        onValueChange={setTab}
        items={[
          { value: "dat-lich", label: "Đặt lịch khám", icon: <Calendar aria-hidden />, content: <BookingSearch departments={departments} dates={dates} /> },
          { value: "tro-ly", label: "Hỏi An Tâm AI", icon: <MessageCircle aria-hidden />, content: <AskAiForm /> },
        ]}
      />
      {holdMinutes !== null && (
        <p className="absolute top-4 right-8 hidden items-center gap-2 text-sm text-ink-muted lg:flex">
          <Clock aria-hidden className="size-4 text-primary-600" />
          Chọn giờ để giữ chỗ trong {holdMinutes} phút
        </p>
      )}
    </div>
  );
}
