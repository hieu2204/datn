"use client";

import { Calendar, CalendarPlus, Mail, Plus } from "lucide-react";
import Link from "next/link";
import { useRef } from "react";
import { cn } from "@/lib/cn";
import { relationLabels } from "@/lib/labels";
import { useStayInPages, useUrlParams } from "@/features/public/use-url-params";
import { useHospital, usePatients } from "@/features/booking/queries";
import { AppointmentCard } from "@/components/domain/appointment";
import { PageHeader } from "@/components/layout/page-header";
import { Avatar } from "@/components/ui/avatar";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/components/ui/pagination";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { AffectedNotice } from "./affected-notice";
import { AppointmentActions, hasActions, useBlockedText } from "./appointment-actions";
import { useAppointments, type AppointmentTab } from "./queries";

const tabs: { value: AppointmentTab; slug: string; label: string; empty: { title: string; description: string } }[] = [
  { value: "upcoming", slug: "sap-toi", label: "Sắp tới", empty: { title: "Bạn chưa có lịch hẹn sắp tới", description: "Chọn bác sĩ và giờ còn trống, lịch hẹn sẽ hiện ở đây kèm mã QR check-in." } },
  { value: "completed", slug: "da-kham", label: "Đã khám", empty: { title: "Chưa có lần khám nào", description: "Sau khi khám xong, bạn xem lại và đánh giá bác sĩ ở đây." } },
  { value: "cancelled", slug: "da-huy", label: "Đã hủy", empty: { title: "Không có lịch đã hủy", description: "Lịch đã hủy hoặc vắng mặt sẽ nằm ở mục này." } },
];

function PatientsCard() {
  const { data, isError } = usePatients();
  if (isError) return null;
  return (
    <section aria-labelledby="ho-so-title" className="rounded-lg border border-line bg-surface p-5 shadow-sm lg:p-6">
      <h2 id="ho-so-title" className="text-lg font-semibold">
        Hồ sơ người khám
      </h2>
      {data ? (
        <ul className="mt-4 flex flex-col gap-3.5">
          {data.items.map((patient) => (
            <li key={patient.id} className="flex items-center gap-3.5">
              <Avatar name={patient.full_name} size="sm" className="size-10" />
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">{patient.full_name}</span>
                <span className="block text-13 text-ink-muted">
                  {relationLabels[patient.relation]} · {patient.age} tuổi
                </span>
              </span>
            </li>
          ))}
          {data.items.length === 0 && <li className="text-sm text-ink-muted">Chưa có hồ sơ nào.</li>}
        </ul>
      ) : (
        <Skeleton className="mt-4 h-28 rounded-md" />
      )}
      <Button asChild variant="soft" fullWidth className="mt-5">
        <Link href="/tai-khoan/ho-so">
          <Plus aria-hidden />
          {data ? `Thêm hồ sơ (tối đa ${data.limit})` : "Quản lý hồ sơ"}
        </Link>
      </Button>
    </section>
  );
}

export function AppointmentList() {
  const [params, setParams] = useUrlParams();
  const top = useRef<HTMLDivElement>(null);
  const blockedText = useBlockedText();
  const policies = useHospital()?.policies;
  const current = tabs.find(({ slug }) => slug === params.get("muc")) ?? tabs[0]!;
  const page = Math.max(1, Math.trunc(Number(params.get("trang"))) || 1);
  const { data, error, isPending, isPlaceholderData, isLoadingError, isFetching, refetch } = useAppointments(current.value, page);
  useStayInPages(isPlaceholderData ? undefined : data, setParams);

  return (
    <div ref={top} className="scroll-mt-24">
      <Breadcrumb items={[{ label: "Trang chủ", href: "/" }, { label: "Tài khoản", href: "/tai-khoan" }, { label: "Lịch của tôi" }]} />
      <div className="mt-6 grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22.5rem]">
        <div className="min-w-0">
          <PageHeader
            title="Lịch của tôi"
            icon={Calendar}
            size="lg"
            actions={
              <Button asChild className="max-sm:hidden">
                <Link href="/dat-lich">
                  <CalendarPlus aria-hidden />
                  Đặt lịch mới
                </Link>
              </Button>
            }
          />
          <Tabs
            aria-label="Nhóm lịch hẹn"
            appearance="pill"
            className="mt-5"
            value={current.value}
            onValueChange={(value) => {
              const slug = tabs.find((tab) => tab.value === value)?.slug;
              setParams({ muc: slug === "sap-toi" ? null : slug, trang: null });
            }}
            items={tabs.map(({ value, label }) => ({ value, label, count: data?.counts[value] }))}
          >
            {isPending && (
              <LoadingRegion label="Đang tải lịch hẹn" className="flex flex-col gap-4">
                {[0, 1, 2].map((item) => (
                  <Skeleton key={item} className="h-36 rounded-md" />
                ))}
              </LoadingRegion>
            )}
            {isLoadingError && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="rounded-lg border border-line bg-surface" />}
            {data && (
              <div aria-busy={isPlaceholderData} className={cn("transition-opacity", isPlaceholderData && "pointer-events-none opacity-50")}>
                {data.items.length === 0 ? (
                  <EmptyState
                    icon={Calendar}
                    className="rounded-lg border border-line bg-surface shadow-xs"
                    {...current.empty}
                    action={
                      <Button asChild>
                        <Link href="/dat-lich">Đặt lịch khám</Link>
                      </Button>
                    }
                  />
                ) : (
                  <ul className="flex flex-col gap-4">
                    {data.items.map((appointment) => {
                      const blocked = appointment.needs_action_reason ? null : blockedText(appointment);
                      return (
                        <li key={appointment.code}>
                          <AffectedNotice appointment={appointment} className="mb-2" />
                          <AppointmentCard as="h2" appointment={appointment} actions={hasActions(appointment) ? <AppointmentActions appointment={appointment} /> : undefined} />
                          {blocked && <p className="mt-2 px-1 text-13 text-ink-muted">{blocked}</p>}
                        </li>
                      );
                    })}
                  </ul>
                )}
                {policies && current.value === "upcoming" && data.items.length > 0 && (
                  <p className="mt-4 px-1 text-13 text-ink-muted">
                    Chỉ đổi hoặc hủy được trước giờ khám ít nhất {policies.change_cancel_min_hours} tiếng. Mỗi lịch được đổi tối đa {policies.max_reschedules} lần.
                  </p>
                )}
                {data.total > data.page_size && (
                  <Pagination
                    page={data.page}
                    pageSize={data.page_size}
                    total={data.total}
                    unit="lịch hẹn"
                    className="mt-6"
                    onPageChange={(next) => {
                      setParams({ trang: next === 1 ? null : String(next) });
                      top.current?.scrollIntoView();
                    }}
                  />
                )}
              </div>
            )}
          </Tabs>
        </div>
        <aside aria-label="Thông tin thêm" className="flex flex-col gap-5">
          <PatientsCard />
          <section className="rounded-lg border border-primary-100 bg-primary-50 p-5 lg:p-6">
            <h2 className="flex items-center gap-2.5 font-semibold text-primary-700">
              <Mail aria-hidden className="size-5" />
              Nhắc lịch qua email
            </h2>
            <p className="mt-2 text-sm">Lịch có bật nhắc sẽ gửi thư trước giờ khám 24 giờ và 2 giờ.</p>
            <Link href="/hop-thu-demo" className="touch-target mt-3 inline-block rounded-sm text-sm font-semibold text-primary-700 underline-offset-4 hover:underline">
              Mở hộp thư demo
            </Link>
          </section>
        </aside>
      </div>
    </div>
  );
}
