"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { SearchX, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { addDays, formatDayMonth, toDateStr } from "@/lib/format";
import { DoctorCard } from "@/components/domain/doctor-card";
import { Button } from "@/components/ui/button";
import { FilterChip } from "@/components/ui/chip";
import { Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { SearchInput } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { useStayInPages, useUrlParams } from "../use-url-params";
import { FilterPanel } from "./filter-panel";
import {
  DEPARTMENTS_KEY,
  doctorsKey,
  feeOptions,
  FILTER_PARAMS,
  genderOptions,
  HOSPITAL_KEY,
  PARAM,
  parseFilters,
  sessionOptions,
  sortOptions,
  titleOptions,
  toQuery,
  type DoctorFilters,
} from "./filters";

const STALE = 5 * 60_000;
const TYPING_DELAY = 350;

/** Ô tìm tên ở đầu trang: gõ xong mới ghi lên URL. */
export function DoctorNameSearch() {
  const [params, setParams] = useUrlParams();
  const applied = parseFilters(params).text;
  const [draft, setDraft] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  function commit(text: string) {
    clearTimeout(timer.current);
    setParams({ [PARAM.text]: text.trim(), [PARAM.page]: null }, { replace: true });
    setDraft(null);
  }

  return (
    <form
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        commit(draft ?? applied);
      }}
      className="max-w-xl"
    >
      <SearchInput
        aria-label="Tìm theo tên bác sĩ"
        placeholder={'Tìm theo tên bác sĩ, ví dụ "Lê Minh"'}
        maxLength={100}
        value={draft ?? applied}
        onChange={(event) => {
          const text = event.target.value;
          setDraft(text);
          clearTimeout(timer.current);
          timer.current = setTimeout(() => commit(text), TYPING_DELAY);
        }}
        className="h-12 border-line shadow-sm"
      />
    </form>
  );
}

const labelOf = (options: readonly { value: string; label: string }[], value: string) => options.find((option) => option.value === value)?.label ?? value;

/** Các viên lọc đang áp dụng; bấm để bỏ đúng một điều kiện. */
function activeFilters(filters: DoctorFilters, departmentName: string | undefined) {
  const without = <T extends string>(values: readonly T[], value: T) => values.filter((item) => item !== value);
  return [
    filters.departmentId && { label: departmentName ?? filters.departmentId, changes: { [PARAM.department]: null } },
    filters.text.trim() && { label: `Tên “${filters.text.trim()}”`, changes: { [PARAM.text]: null } },
    filters.date && { label: formatDayMonth(filters.date), changes: { [PARAM.date]: null, [PARAM.session]: null } },
    filters.session && { label: labelOf(sessionOptions, filters.session), changes: { [PARAM.session]: null } },
    ...filters.titles.map((value) => ({ label: labelOf(titleOptions, value), changes: { [PARAM.title]: without(filters.titles, value) } })),
    ...filters.genders.map((value) => ({ label: `Bác sĩ ${labelOf(genderOptions, value).toLocaleLowerCase("vi")}`, changes: { [PARAM.gender]: without(filters.genders, value) } })),
    ...filters.fees.map((value) => ({ label: labelOf(feeOptions, value), changes: { [PARAM.fee]: without(filters.fees, value) } })),
    filters.bhyt && { label: "BHYT", changes: { [PARAM.bhyt]: null } },
  ].filter((item) => typeof item === "object" && item !== null);
}

function heading(total: number, filters: DoctorFilters, departmentName: string | undefined): string {
  const session = filters.session ? `${labelOf(sessionOptions, filters.session).toLocaleLowerCase("vi")} ` : "";
  return [`${total} bác sĩ`, departmentName && `khoa ${departmentName}`, filters.date && `có lịch ${session}${formatDayMonth(filters.date)}`].filter(Boolean).join(" ");
}

export function DoctorSearch() {
  const [params, setParams] = useUrlParams();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const results = useRef<HTMLDivElement>(null);
  const filters = parseFilters(params);
  const query = toQuery(filters);

  const { data, error, isPending, isPlaceholderData, isFetching, isLoadingError, refetch } = useQuery({
    queryKey: doctorsKey(query),
    queryFn: ({ signal }) => api.get("/doctors", { query, signal }),
    placeholderData: keepPreviousData,
  });
  useStayInPages(isPlaceholderData ? undefined : data, setParams);
  const departments = useQuery({ queryKey: DEPARTMENTS_KEY, queryFn: ({ signal }) => api.get("/departments", { signal }), staleTime: STALE }).data?.items ?? [];
  const hospital = useQuery({ queryKey: HOSPITAL_KEY, queryFn: ({ signal }) => api.get("/hospital", { signal }), staleTime: STALE }).data;
  const today = hospital && toDateStr(hospital.server_now);
  const dates = hospital && today ? { today, max: addDays(today, hospital.policies.book_ahead_days) } : null;

  const change = (changes: Record<string, string | string[] | null | undefined>) => setParams({ [PARAM.page]: null, ...changes });
  const clearAll = () => change(Object.fromEntries(FILTER_PARAMS.map((name) => [name, null])));
  const departmentName = departments.find(({ id }) => id === filters.departmentId)?.name;
  const active = activeFilters(filters, departmentName);
  const panel = <FilterPanel filters={filters} departments={departments} dates={dates} onChange={change} />;

  return (
    <div className="container-page grid grid-cols-1 items-start gap-6 py-8 lg:grid-cols-[18.5rem_minmax(0,1fr)] lg:py-10">
      <aside aria-label="Bộ lọc" className="hidden overflow-hidden rounded-lg border border-line bg-surface py-3 shadow-sm lg:sticky lg:top-24 lg:flex lg:max-h-[calc(100dvh-7rem)] lg:flex-col">
        {/* Vùng cuộn nằm trong thẻ và lùi khỏi hai góc bo, nên thanh cuộn không lấn ra viền. */}
        <div className="min-h-0 overflow-y-auto px-5 py-2">
          <div className="mb-5 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Bộ lọc</h2>
            {active.length > 0 && (
              <Button variant="link" size="sm" className="touch-target" onClick={clearAll}>
                Xóa lọc
              </Button>
            )}
          </div>
          {panel}
        </div>
      </aside>

      <div ref={results} className="min-w-0 scroll-mt-24">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
          <div className="min-w-0">
            <h2 aria-live="polite" className="text-xl font-semibold">
              {data ? heading(data.total, filters, departmentName) : "Danh sách bác sĩ"}
            </h2>
            {active.length > 0 && (
              <ul aria-label="Bộ lọc đang dùng" className="mt-3 flex flex-wrap gap-2">
                {active.map(({ label, changes }) => (
                  <li key={label}>
                    <FilterChip label={label} onRemove={() => change(changes)}>
                      {label}
                    </FilterChip>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="flex w-full items-end gap-3 sm:w-auto">
            <Drawer
              open={drawerOpen}
              onOpenChange={setDrawerOpen}
              title="Bộ lọc"
              trigger={
                <Button variant="secondary" className="lg:hidden">
                  <SlidersHorizontal aria-hidden />
                  Lọc{active.length > 0 && ` (${active.length})`}
                </Button>
              }
            >
              <div className="p-5">{panel}</div>
              <div className="sticky bottom-0 grid grid-cols-2 gap-2.5 border-t border-line bg-surface p-4">
                <Button variant="secondary" disabled={active.length === 0} onClick={clearAll}>
                  Xóa lọc
                </Button>
                <Button onClick={() => setDrawerOpen(false)}>{data ? `Xem ${data.total} bác sĩ` : "Xem kết quả"}</Button>
              </div>
            </Drawer>
            <Field label="Sắp xếp" className="flex-1 sm:w-64 sm:flex-none">
              <Select value={filters.sort} onValueChange={(sort) => change({ [PARAM.sort]: sort === "earliest" ? null : sort })} options={sortOptions} />
            </Field>
          </div>
        </div>

        {isPending && (
          <LoadingRegion label="Đang tìm bác sĩ" className="flex flex-col gap-4">
            {[0, 1, 2, 3].map((item) => (
              <Skeleton key={item} className="h-48 rounded-md" />
            ))}
          </LoadingRegion>
        )}
        {isLoadingError && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="rounded-md border border-line bg-surface" />}
        {data && (
          <div aria-busy={isPlaceholderData} className={cn("transition-opacity", isPlaceholderData && "opacity-60")}>
            {data.items.length === 0 ? (
              <EmptyState
                icon={SearchX}
                className="rounded-md border border-line bg-surface shadow-xs"
                title="Chưa tìm thấy bác sĩ phù hợp"
                description={filters.date ? "Không còn bác sĩ nào trống giờ theo điều kiện này. Thử chọn ngày khác hoặc bỏ bớt bộ lọc." : "Thử bỏ bớt bộ lọc hoặc kiểm tra lại tên bác sĩ."}
                action={
                  <>
                    {active.length > 0 && <Button onClick={clearAll}>Xóa bộ lọc</Button>}
                    <Button asChild variant="secondary">
                      <Link href="/tro-ly">Hỏi An Tâm AI</Link>
                    </Button>
                  </>
                }
              />
            ) : (
              <ul className="flex flex-col gap-4">
                {data.items.map((doctor) => (
                  <li key={doctor.id}>
                    <DoctorCard doctor={doctor} />
                  </li>
                ))}
              </ul>
            )}
            <Pagination
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              unit="bác sĩ"
              className="mt-6"
              onPageChange={(page) => {
                setParams({ [PARAM.page]: page === 1 ? null : String(page) });
                results.current?.scrollIntoView();
              }}
            />
          </div>
        )}
      </div>
    </div>
  );
}
