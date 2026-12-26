"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Check, SearchX, Sparkles, UsersRound } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { Department, DoctorCard } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDayMonth, formatWeekday } from "@/lib/format";
import { HOTLINE, HOTLINE_HOURS, telHref } from "@/lib/site";
import { DeptIcon } from "@/components/domain/dept-icon";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { Price } from "@/components/domain/price";
import { Rating } from "@/components/domain/rating";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/input";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { feeRangeText } from "./fee-range";
import { ActionBar, StepCard } from "./layout";
import { departmentsQuery, useDepartmentDoctors, useHospital } from "./queries";

const FEATURED = 8;
const SEARCH_DELAY = 250;

function useDebounced(value: string, delay: number) {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return settled;
}

function DepartmentOption({ department, selected, onSelect }: { department: Department; selected: boolean; onSelect: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      data-testid={`dept-${department.id}`}
      onClick={onSelect}
      className={cn(
        "group flex min-h-14 items-center gap-2.5 rounded-md border px-3 py-2 text-left text-sm font-medium transition-[border-color,background-color,box-shadow,transform] duration-(--duration-card) ease-out",
        selected ? "border-primary-600 bg-primary-50 text-primary-700 shadow-sm ring-1 ring-primary-600" : "border-line bg-surface hover:-translate-y-0.5 hover:border-primary-400 hover:shadow-md",
      )}
    >
      <DeptIcon id={department.id} size="sm" className="transition-transform duration-(--duration-card) ease-out group-hover:scale-105" />
      <span className="min-w-0 leading-5">{department.short_name}</span>
    </button>
  );
}

interface ChoiceProps {
  checked: boolean;
  onSelect: () => void;
  testId: string;
}

const choiceClasses =
  "group relative flex cursor-pointer items-center gap-3 rounded-md border border-line bg-surface p-3.5 transition-[border-color,background-color,box-shadow] duration-(--duration-card) ease-out hover:border-primary-400 hover:shadow-md has-checked:border-primary-600 has-checked:bg-primary-50 has-checked:shadow-sm has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring sm:gap-4 sm:p-4";

/** Nút radio thật, nhìn thấy được bằng vòng tròn vẽ bên cạnh. */
export function RadioDot({ name, checked, onSelect, testId }: ChoiceProps & { name: string }) {
  return (
    <>
      <input type="radio" name={name} checked={checked} onChange={onSelect} data-testid={testId} className="sr-only" />
      <span aria-hidden className={cn("flex size-5 shrink-0 items-center justify-center rounded-full border-[1.5px] bg-surface transition-colors", checked ? "border-primary-600" : "border-line-strong")}>
        <span className={cn("size-2.5 rounded-full bg-primary-600 transition-transform duration-200", !checked && "scale-0")} />
      </span>
    </>
  );
}

export { choiceClasses };

function DoctorOption({ doctor, ...choice }: ChoiceProps & { doctor: DoctorCard }) {
  const next = doctor.next_slots[0];
  return (
    <label className={choiceClasses}>
      <RadioDot name="doctor" {...choice} />
      <DoctorAvatar doctor={doctor} size="md" className="ring-2 ring-surface" />
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-x-3">
          <span className="font-semibold">{doctor.display_name}</span>
          <Rating value={doctor.rating} count={doctor.review_count} />
        </span>
        <span className="mt-0.5 block text-13 text-ink-muted">
          {doctor.years_experience} năm kinh nghiệm
          {next ? (
            <>
              {" · "}
              <span className="text-ink">
                Sớm nhất {next.time} {formatWeekday(next.starts_at)} {formatDayMonth(next.starts_at)}
              </span>
            </>
          ) : (
            " · Chưa có giờ trống trong 7 ngày tới"
          )}
        </span>
      </span>
      <Price value={doctor.fee} className="text-sm sm:text-base" />
    </label>
  );
}

function DoctorChoices({ departmentId, doctorId, onSelect }: { departmentId: string; doctorId: string | null; onSelect: (id: string | null) => void }) {
  const { data, isPending, error, refetch, isFetching } = useDepartmentDoctors(departmentId);
  if (isPending) {
    return (
      <LoadingRegion label="Đang tải bác sĩ" className="flex flex-col gap-3">
        {[0, 1, 2].map((key) => (
          <Skeleton key={key} className="h-20 rounded-md" />
        ))}
      </LoadingRegion>
    );
  }
  if (!data) return <ErrorState error={error} onRetry={() => void refetch()} retrying={isFetching} className="py-8" />;
  if (data.items.length === 0) return <EmptyState title="Khoa chưa có bác sĩ nhận lịch" description={`Hãy chọn khoa khác hoặc gọi ${HOTLINE}.`} className="py-8" />;
  return (
    <div role="radiogroup" aria-labelledby="doctor-heading" className="flex animate-fade-in flex-col gap-3">
      <label className={choiceClasses}>
        <RadioDot name="doctor" checked={doctorId === null} onSelect={() => onSelect(null)} testId="doctor-any" />
        <span aria-hidden className="flex size-12 shrink-0 items-center justify-center rounded-full bg-teal-50 text-teal-700">
          <UsersRound className="size-5.5" strokeWidth={1.75} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-semibold">Bác sĩ nào cũng được</span>
          <span className="mt-0.5 block text-13 text-ink-muted">Hiện giờ trống của cả {data.items.length} bác sĩ trong khoa, dễ có giờ sớm hơn</span>
          <span className="mt-0.5 block text-sm font-medium">{feeRangeText(data.items)}</span>
        </span>
      </label>
      {data.items.map((doctor) => (
        <DoctorOption key={doctor.id} doctor={doctor} checked={doctor.id === doctorId} onSelect={() => onSelect(doctor.id)} testId={`doctor-${doctor.id}`} />
      ))}
    </div>
  );
}

interface StepDoctorProps {
  departmentId: string | null;
  doctorId: string | null;
  onDepartment: (id: string) => void;
  onDoctor: (id: string | null) => void;
  onNext: () => void;
}

export function StepDoctor({ departmentId, doctorId, onDepartment, onDoctor, onNext }: StepDoctorProps) {
  const [search, setSearch] = useState("");
  const [showAll, setShowAll] = useState(false);
  const doctorsRef = useRef<HTMLElement>(null);
  const query = useDebounced(search.trim(), SEARCH_DELAY);
  const all = useQuery(departmentsQuery(""));
  const found = useQuery(departmentsQuery(query));

  const items = found.data?.items ?? [];
  const selected = all.data?.items.find(({ id }) => id === departmentId);
  const featured = items.slice(0, FEATURED);
  // Khoa đang chọn luôn nhìn thấy dù danh sách đang rút gọn.
  const collapsed = selected && !featured.some(({ id }) => id === selected.id) ? [...featured.slice(0, FEATURED - 1), selected] : featured;
  const visible = query || showAll ? items : collapsed;

  function chooseDepartment(id: string) {
    onDepartment(id);
    requestAnimationFrame(() => {
      const box = doctorsRef.current?.getBoundingClientRect();
      if (box && box.top > window.innerHeight * 0.6) doctorsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  return (
    <StepCard>
      <h2 id="dept-heading" className="text-lg font-semibold lg:text-xl">
        Bạn muốn khám chuyên khoa nào?
      </h2>
      <div className="mt-4">
        <SearchInput aria-label="Tìm chuyên khoa" placeholder="Tìm chuyên khoa hoặc triệu chứng, ví dụ đau họng" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>
      <div className="mt-4">
        {found.isPending ? (
          <LoadingRegion label="Đang tải chuyên khoa" className="grid grid-cols-2 gap-2.5 md:grid-cols-4 lg:gap-3">
            {Array.from({ length: FEATURED }, (_, index) => (
              <Skeleton key={index} className="h-14 rounded-md" />
            ))}
          </LoadingRegion>
        ) : found.isLoadingError ? (
          <ErrorState error={found.error} onRetry={() => void found.refetch()} retrying={found.isFetching} className="py-8" />
        ) : visible.length === 0 ? (
          <EmptyState
            icon={SearchX}
            title="Không có chuyên khoa phù hợp"
            description={`Không tìm thấy khoa nào cho "${query}". Thử từ khác hoặc mô tả triệu chứng cho trợ lý.`}
            className="py-8"
            action={
              <Button variant="secondary" onClick={() => setSearch("")}>
                Xóa tìm kiếm
              </Button>
            }
          />
        ) : (
          <div role="group" aria-labelledby="dept-heading" className="grid grid-cols-2 gap-2.5 md:grid-cols-4 lg:gap-3">
            {visible.map((department) => (
              <DepartmentOption key={department.id} department={department} selected={department.id === departmentId} onSelect={() => chooseDepartment(department.id)} />
            ))}
          </div>
        )}
      </div>
      {!query && items.length > FEATURED && (
        <button type="button" aria-expanded={showAll} onClick={() => setShowAll(!showAll)} className="touch-target mt-4 rounded-sm text-sm font-semibold hover:text-primary-700">
          {showAll ? "Thu gọn" : `Xem tất cả ${items.length} chuyên khoa`}
        </button>
      )}
      <Link
        href="/tro-ly"
        className="group mt-5 flex items-center gap-3 rounded-md bg-teal-50 px-4 py-3 text-sm font-medium text-teal-700 transition-colors hover:bg-teal-100"
      >
        <Sparkles aria-hidden className="size-5 shrink-0" strokeWidth={1.75} />
        <span className="flex-1">Chưa biết khám khoa nào? Mô tả triệu chứng cho trợ lý AI để được gợi ý</span>
        <ArrowRight aria-hidden className="size-4 shrink-0 transition-transform group-hover:translate-x-1" />
      </Link>

      {departmentId && (
        <section ref={doctorsRef} className="mt-7 scroll-mt-24">
          <h2 id="doctor-heading" className="mb-4 text-lg font-semibold lg:text-xl">
            Chọn bác sĩ khoa {selected?.name ?? ""}
          </h2>
          <DoctorChoices key={departmentId} departmentId={departmentId} doctorId={doctorId} onSelect={onDoctor} />
        </section>
      )}

      <ActionBar
        back={
          <Button variant="ghost" asChild className="max-lg:hidden">
            <Link href="/">Hủy</Link>
          </Button>
        }
      >
        <Button size="lg" disabled={!departmentId} onClick={onNext} className="w-full lg:w-56" data-testid="to-step-2">
          Chọn ngày khám
          <ArrowRight aria-hidden />
        </Button>
      </ActionBar>
    </StepCard>
  );
}

export function PrepareAside() {
  const hospital = useHospital();
  const notes = [
    "Thẻ BHYT và căn cước nếu khám bảo hiểm",
    "Kết quả xét nghiệm, đơn thuốc cũ (nếu có)",
    "Đến trước giờ hẹn 15 phút để làm thủ tục",
    hospital && `Lịch được giữ ${hospital.policies.hold_minutes} phút khi bạn chọn giờ`,
  ].filter((note) => typeof note === "string");
  return (
    <section aria-labelledby="prepare-heading" className="overflow-hidden rounded-lg border border-line bg-surface shadow-sm">
      <div className="relative h-36">
        <Image src="/images/facility/lobby.webp" loading="eager" alt="" fill sizes="(min-width: 1024px) 24rem, 100vw" className="object-cover" />
        <div aria-hidden className="absolute inset-0 bg-linear-to-t from-surface via-surface/20 to-transparent" />
      </div>
      <div className="p-5 pt-2 lg:p-6 lg:pt-2">
        <h2 id="prepare-heading" className="text-lg font-semibold">
          Cần chuẩn bị gì?
        </h2>
        <ul className="mt-3 flex flex-col gap-2.5 text-sm">
          {notes.map((note) => (
            <li key={note} className="flex gap-2.5">
              <Check aria-hidden className="mt-0.5 size-4 shrink-0 text-success" strokeWidth={2.5} />
              {note}
            </li>
          ))}
        </ul>
        <p className="mt-5 border-t border-line pt-4 text-13 text-ink-muted">
          Cần người hỗ trợ? Gọi{" "}
          <a href={telHref(HOTLINE)} className="touch-target rounded-sm font-semibold text-primary-700 hover:underline">
            {HOTLINE}
          </a>{" "}
          ({HOTLINE_HOURS})
        </p>
      </div>
    </section>
  );
}
