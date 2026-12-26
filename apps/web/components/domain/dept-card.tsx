import { ArrowRight, MapPin } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/cn";
import type { Department } from "@/lib/api/types";
import { DeptIcon } from "./dept-icon";

/** Thẻ khoa đầy đủ cho trang Chuyên khoa. */
export function DeptCard({ department, href = `/chuyen-khoa/${department.id}`, className }: { department: Department; href?: string; className?: string }) {
  return (
    <Link
      href={href}
      className={cn(
        "group flex h-full flex-col rounded-lg border border-line bg-surface p-5 shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-md",
        className,
      )}
    >
      <span className="flex items-start justify-between">
        <DeptIcon id={department.id} size="lg" />
        <ArrowRight aria-hidden className="size-5 text-ink-muted transition-[transform,color] duration-(--duration-card) ease-out group-hover:translate-x-1 group-hover:text-primary-600" />
      </span>
      <span className="mt-4 text-lg font-semibold text-ink group-hover:text-primary-700">{department.name}</span>
      <span className="mt-1 line-clamp-2 text-sm text-ink-muted">{department.description}</span>
      <span className="mt-auto flex flex-wrap items-center gap-x-4 gap-y-1 pt-4 text-13 text-ink-muted">
        <span className="flex items-center gap-1.5">
          <MapPin aria-hidden className="size-4" />
          {department.location}
        </span>
        <span>{department.doctor_count} bác sĩ</span>
      </span>
    </Link>
  );
}

/** Ô vuông chọn khoa: icon trên, tên dưới (mobile và bước 1 đặt lịch). */
export function DeptTile({ department, href, onSelect, selected = false }: { department: Pick<Department, "id" | "name" | "short_name">; href?: string; onSelect?: () => void; selected?: boolean }) {
  const classes = cn(
    "flex min-h-22 w-full flex-col items-center justify-center gap-2 rounded-md border px-2 py-3 text-center text-13 font-medium transition-[border-color,background-color,box-shadow]",
    selected ? "border-primary-600 bg-primary-50 text-primary-700 shadow-xs" : "border-line bg-surface text-ink hover:border-primary-400 hover:shadow-sm",
  );
  const content = (
    <>
      <DeptIcon id={department.id} appearance="plain" />
      {department.short_name}
    </>
  );
  if (href) {
    return (
      <Link href={href} className={classes}>
        {content}
      </Link>
    );
  }
  return (
    <button type="button" aria-pressed={selected} onClick={onSelect} className={classes}>
      {content}
    </button>
  );
}
