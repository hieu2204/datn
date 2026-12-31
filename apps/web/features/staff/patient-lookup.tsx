"use client";

import { CalendarPlus, CalendarX2, ChevronRight, CreditCard, IdCard, ClipboardList, Phone, SearchX, ShieldCheck, UserRoundSearch, UserSearch, Cake } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SearchInput } from "@/components/ui/input";
import { LoadingRegion, Skeleton, SkeletonText } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import type { StaffPatient } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDate, formatDateTime } from "@/lib/format";
import { personFacts } from "./cells";
import { EditPatient } from "./edit-patient";
import { LinkAccount, UnlinkAccount } from "./link-account";
import { usePatientDetail, usePatientSearch } from "./queries";
import { AppointmentTable } from "./reception-today";
import { RevealPhone } from "./reveal-phone";

export function PatientLookup({ patientId }: { patientId: string | null }) {
  const router = useRouter();
  const [draft, setDraft] = useState("");
  const [q, setQ] = useState("");
  const search = usePatientSearch(q);
  const open = (id: string) => router.push(`/le-tan/tra-cuu?bn=${encodeURIComponent(id)}`, { scroll: false });

  return (
    <>
      <PageHeader title="Tra cứu bệnh nhân" icon={UserRoundSearch} tone="teal" description="Tìm theo số điện thoại hoặc họ tên. Mỗi lần mở hồ sơ đều được ghi nhật ký." />
      <form
        role="search"
        className="mt-6 flex gap-2.5"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(draft.trim());
          // Tìm người khác thì đóng hồ sơ đang mở, tránh đặt lịch nhầm cho bệnh nhân trước.
          if (patientId) router.replace("/le-tan/tra-cuu", { scroll: false });
        }}
      >
        <SearchInput autoFocus={!patientId} aria-label="Tìm bệnh nhân" placeholder="Số điện thoại hoặc họ tên, có dấu hay không dấu đều được" value={draft} maxLength={100} onChange={(event) => setDraft(event.target.value)} className="shadow-xs" />
        <Button type="submit" className="h-11 lg:h-11" disabled={!draft.trim()} loading={search.isFetching}>
          Tìm
        </Button>
      </form>

      <div className={cn("mt-6 grid grid-cols-1 items-start gap-5", q && "xl:grid-cols-[21rem_minmax(0,1fr)]")}>
        {q && (
          <section aria-label="Bệnh nhân tìm được" className="overflow-hidden rounded-16 border border-line bg-surface shadow-xs">
            <h2 className="border-b border-line bg-muted px-4 py-3 text-sm font-medium text-ink-muted" aria-live="polite">
              {search.data ? `${search.data.items.length} hồ sơ khớp “${q}”` : `Đang tìm “${q}”`}
            </h2>
            {search.isError ? (
              <ErrorState error={search.error} onRetry={() => void search.refetch()} />
            ) : search.isPending ? (
              <LoadingRegion className="flex flex-col gap-3 p-4">
                {[0, 1, 2].map((index) => (
                  <Skeleton key={index} className="h-14" />
                ))}
              </LoadingRegion>
            ) : search.data.items.length === 0 ? (
              <EmptyState
                icon={SearchX}
                title="Chưa có hồ sơ"
                description="Bệnh nhân mới thì tạo hồ sơ ngay khi đặt lịch hộ."
                action={
                  <Button asChild size="sm">
                    <Link href="/le-tan/dat-ho">Đặt lịch hộ</Link>
                  </Button>
                }
              />
            ) : (
              <ul className="max-h-[34rem] divide-y divide-line overflow-y-auto">
                {search.data.items.map((patient) => (
                  <li key={patient.id}>
                    <PatientOption patient={patient} selected={patient.id === patientId} onSelect={() => open(patient.id)} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
        {patientId ? (
          <PatientProfile key={patientId} id={patientId} />
        ) : (
          <EmptyState
            icon={UserSearch}
            title={q ? "Chọn một bệnh nhân" : "Tìm hồ sơ để bắt đầu"}
            description="Hồ sơ gồm thông tin liên hệ đã che bớt và các lịch hẹn. Lý do khám và ghi chú bác sĩ không hiện với lễ tân."
            className="rounded-lg border border-dashed border-line-strong bg-surface"
          />
        )}
      </div>
    </>
  );
}

/** Một dòng kết quả, dùng chung với bước chọn bệnh nhân khi đặt hộ. */
export function PatientOption({ patient, selected, onSelect }: { patient: StaffPatient; selected: boolean; onSelect: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={cn("group flex min-h-16 w-full items-center gap-3 px-4 py-3 text-left transition-colors focus-visible:-outline-offset-2", selected ? "bg-primary-50" : "hover:bg-subtle")}
    >
      <Avatar name={patient.full_name} tone={selected ? "primary" : "muted"} className={cn(selected && "bg-surface")} />
      <span className="min-w-0 flex-1">
        <span className="flex items-center justify-between gap-2">
          <span className="truncate font-medium">{patient.full_name}</span>
          {patient.upcoming_count > 0 && <span className="shrink-0 text-xs font-medium text-primary-700">{patient.upcoming_count} lịch sắp tới</span>}
        </span>
        <span className="block truncate text-13 text-ink-muted tabular-nums">
          {formatDate(patient.dob)} · {patient.phone_masked ?? "Chưa có số điện thoại"}
        </span>
      </span>
      <ChevronRight aria-hidden className="size-4 shrink-0 text-ink-muted transition-transform group-hover:translate-x-0.5" />
    </button>
  );
}

function PatientProfile({ id }: { id: string }) {
  const detail = usePatientDetail(id);
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} className="rounded-lg border border-line bg-surface" />;
  if (detail.isPending) {
    return (
      <LoadingRegion label="Đang mở hồ sơ">
        <Card radius="lg" className="flex items-center gap-5">
          <Skeleton className="size-18 rounded-full" />
          <SkeletonText lines={2} className="flex-1" />
        </Card>
        <Skeleton className="mt-5 h-60 rounded-16" />
      </LoadingRegion>
    );
  }
  const patient = detail.data;
  const facts = [
    { icon: Cake, label: "Ngày sinh", value: formatDate(patient.dob) },
    { icon: Phone, label: "Điện thoại", value: <RevealPhone patient={patient} /> },
    { icon: CreditCard, label: "Thẻ BHYT", value: patient.bhyt_masked ?? "Chưa có" },
    { icon: IdCard, label: "Tài khoản web", value: patient.has_account ? "Đã liên kết" : patient.pending_link ? "Chờ duyệt nối" : "Chưa có" },
  ];
  return (
    <section aria-label={`Hồ sơ ${patient.full_name}`} className="min-w-0 animate-fade-in">
      <Card radius="lg" padding="none" className="overflow-hidden">
        <div className="flex flex-wrap items-center gap-5 bg-hero p-5 lg:p-6">
          <Avatar name={patient.full_name} size="lg" tone="primary" className="border-4 border-surface shadow-sm" />
          <div className="min-w-0 flex-1 basis-52">
            <h2 className="text-2xl font-bold">{patient.full_name}</h2>
            <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-muted">
              {personFacts(patient)}
              {patient.upcoming_count > 0 && <Badge tone="primary">{patient.upcoming_count} lịch sắp tới</Badge>}
            </p>
          </div>
          {patient.can_edit && <EditPatient patient={patient} />}
          {!patient.has_account && !patient.pending_link && <LinkAccount patient={patient} />}
          {patient.can_unlink && <UnlinkAccount patient={patient} />}
          <Button asChild>
            <Link href={`/le-tan/dat-ho?bn=${encodeURIComponent(patient.id)}`}>
              <CalendarPlus aria-hidden />
              Đặt lịch hộ
            </Link>
          </Button>
        </div>
        <dl className="grid grid-cols-2 gap-px border-t border-line bg-line lg:grid-cols-4">
          {facts.map(({ icon: Icon, label, value }) => (
            <div key={label} className="bg-surface px-5 py-4">
              <dt className="flex items-center gap-1.5 text-13 text-ink-muted">
                <Icon aria-hidden className="size-4" />
                {label}
              </dt>
              <dd className="mt-1 text-sm font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {patient.pending_link && (
        <Alert tone="warning" className="mt-3" data-testid="link-pending">
          Đã xin nối vào tài khoản của {patient.pending_link.account_name} lúc {formatDateTime(patient.pending_link.requested_at)}. Chờ quản trị viên duyệt; người bệnh chưa thấy gì.
        </Alert>
      )}
      <h3 className="mt-6 mb-3 flex items-center gap-2 text-lg font-semibold">
        <ClipboardList aria-hidden className="size-5 text-teal-700" />
        Lịch hẹn ({patient.appointments.length})
      </h3>
      <AppointmentTable
        rows={patient.appointments}
        loading={false}
        showDate
        hidePatient
        caption={`Lịch hẹn của ${patient.full_name}`}
        empty={<EmptyState icon={CalendarX2} title="Chưa có lịch hẹn nào" />}
      />
      <p className="mt-3 flex items-center gap-2 text-13 text-ink-muted">
        <ShieldCheck aria-hidden className="size-4 shrink-0" />
        Số điện thoại và số thẻ được che bớt. Lần mở hồ sơ này đã được ghi nhật ký.
      </p>
    </section>
  );
}
