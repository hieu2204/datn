"use client";

import { ArrowRight, SearchX } from "lucide-react";
import Link from "next/link";
import type { Department } from "@/lib/api/types";
import { DeptIcon } from "@/components/domain/dept-icon";
import { Button } from "@/components/ui/button";
import { ChipGroup } from "@/components/ui/chip";
import { Field } from "@/components/ui/field";
import { SearchInput } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { EmptyState } from "@/components/ui/states";
import { fold } from "../fold";
import { useUrlParams } from "../use-url-params";

const ALL = "all";
const collator = new Intl.Collator("vi");
/** "Tầng 3, nhà B" → "nhà B" */
const buildingOf = ({ location }: Department) => location.split(",").at(-1)?.trim() ?? location;
const distinct = (values: string[]) => [...new Set(values)].sort(collator.compare);

function BrowserCard({ department }: { department: Department }) {
  return (
    <article className="group relative flex h-full flex-col rounded-lg border border-line bg-surface p-5 shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-1 hover:border-primary-200 hover:shadow-md lg:p-6">
      <div className="flex items-center gap-4">
        <DeptIcon id={department.id} size="lg" className="transition-transform duration-200 group-hover:scale-105" />
        <div className="min-w-0">
          <h2 className="text-lg font-semibold group-hover:text-primary-700">
            <Link href={`/chuyen-khoa/${department.id}`} className="rounded-sm after:absolute after:inset-0">
              {department.name}
            </Link>
          </h2>
          <p className="text-13 text-ink-muted">
            {department.doctor_count} bác sĩ · {department.location}
          </p>
        </div>
      </div>
      <p className="mt-4 mb-5 line-clamp-2 text-sm text-ink-muted">{department.description}</p>
      <p aria-hidden className="mt-auto flex items-center gap-1.5 text-sm font-semibold text-primary-700">
        Xem bác sĩ và lịch trống
        <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" />
      </p>
    </article>
  );
}

/** Danh sách khoa ngắn nên lọc ngay trên trình duyệt; điều kiện lọc vẫn nằm trên URL. */
export function DepartmentBrowser({ departments }: { departments: readonly Department[] }) {
  const [params, setParams] = useUrlParams();
  const text = params.get("q") ?? "";
  const building = params.get("khu") ?? ALL;
  const group = params.get("nhom") ?? ALL;
  const byDoctors = params.get("sap-xep") === "so-bac-si";

  const needle = fold(text);
  const shown = departments
    .filter(
      (item) =>
        (building === ALL || buildingOf(item) === building) &&
        (group === ALL || item.group === group) &&
        fold([item.name, item.short_name, item.description, ...item.symptoms].join(" ")).includes(needle),
    )
    .toSorted((a, b) => (byDoctors ? b.doctor_count - a.doctor_count : 0) || collator.compare(a.name, b.name));

  return (
    <div className="container-page py-8 lg:py-10">
      <div className="grid grid-cols-1 items-end gap-4 sm:grid-cols-2 lg:grid-cols-[1fr_18rem_18rem]">
        <Field label="Tìm chuyên khoa" hideLabel className="sm:col-span-2 lg:col-span-1">
          <SearchInput value={text} maxLength={100} placeholder="Tìm chuyên khoa hoặc triệu chứng" onChange={(event) => setParams({ q: event.target.value }, { replace: true })} />
        </Field>
        <Field label="Khu nhà">
          <Select
            value={building}
            onValueChange={(value) => setParams({ khu: value === ALL ? null : value })}
            options={[{ value: ALL, label: "Tất cả" }, ...distinct(departments.map(buildingOf)).map((value) => ({ value, label: value.replace(/^nhà/, "Nhà") }))]}
          />
        </Field>
        <Field label="Sắp xếp">
          <Select
            value={byDoctors ? "so-bac-si" : "ten"}
            onValueChange={(value) => setParams({ "sap-xep": value === "ten" ? null : value })}
            options={[
              { value: "ten", label: "Theo tên A–Z" },
              { value: "so-bac-si", label: "Nhiều bác sĩ nhất" },
            ]}
          />
        </Field>
      </div>
      <ChipGroup
        aria-label="Nhóm chuyên khoa"
        className="mt-4"
        value={group}
        onValueChange={(value) => setParams({ nhom: value === ALL ? null : value })}
        options={[{ value: ALL, label: "Tất cả" }, ...distinct(departments.map((item) => item.group)).map((value) => ({ value, label: value }))]}
      />
      <p role="status" className="sr-only">
        {shown.length} chuyên khoa
      </p>
      {shown.length === 0 ? (
        <EmptyState
          icon={SearchX}
          className="mt-6 rounded-lg border border-line bg-surface shadow-xs"
          title="Không có chuyên khoa phù hợp"
          description="Thử từ khác, ví dụ “đau lưng” hoặc “tim”. Bạn cũng có thể mô tả triệu chứng để trợ lý gợi ý khoa."
          action={
            <>
              <Button onClick={() => setParams({ q: null, khu: null, nhom: null })}>Xóa bộ lọc</Button>
              <Button asChild variant="secondary">
                <Link href={text ? `/tro-ly?q=${encodeURIComponent(text)}` : "/tro-ly"}>Hỏi An Tâm AI</Link>
              </Button>
            </>
          }
        />
      ) : (
        <ul className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((department) => (
            <li key={department.id}>
              <BrowserCard department={department} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
