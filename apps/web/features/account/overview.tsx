"use client";

import { Bell, CalendarPlus, MessageCircle, Search, Star, Users } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { useServerNow } from "@/lib/clock";
import { formatDateLong, formatDateTime } from "@/lib/format";
import { relationLabels } from "@/lib/labels";
import { useMe } from "@/lib/session";
import { usePatients } from "@/features/booking/queries";
import { ArrowLink } from "@/features/public/section";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { AffectedNotice } from "./affected-notice";
import { appointmentPath } from "./appointment-actions";
import { NextVisitCard } from "./next-visit";
import { NotificationRow } from "./notifications";
import { useAppointments, useNotifications } from "./queries";

const actions = [
  { href: "/dat-lich", icon: CalendarPlus, label: "Đặt lịch mới" },
  { href: "/bac-si", icon: Search, label: "Tìm bác sĩ" },
  { href: "/tro-ly", icon: MessageCircle, label: "Hỏi An Tâm AI" },
  { href: "/tai-khoan/ho-so", icon: Users, label: "Hồ sơ người khám" },
];

interface PanelProps {
  title: string;
  link: { href: string; label: string };
  query: { isPending: boolean; isLoadingError: boolean; error: unknown; isFetching: boolean; refetch: () => unknown };
  children: ReactNode;
}

/** Một khối của trang tổng quan, tự lo tải và lỗi để khối khác vẫn dùng được. */
function Panel({ title, link, query, children }: PanelProps) {
  return (
    <section aria-label={title} className="flex flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-xs">
      <div className="flex items-center justify-between gap-4 px-5 pt-5 pb-3 lg:px-6">
        <h2 className="text-lg font-semibold">{title}</h2>
        <ArrowLink href={link.href}>{link.label}</ArrowLink>
      </div>
      {query.isPending ? (
        <div className="px-5 pb-6 lg:px-6">
          <Skeleton className="h-36 rounded-md" />
        </div>
      ) : query.isLoadingError ? (
        <ErrorState error={query.error} retrying={query.isFetching} onRetry={() => void query.refetch()} className="py-6" />
      ) : (
        children
      )}
    </section>
  );
}

export function Overview() {
  const { me } = useMe();
  const now = useServerNow();
  const upcoming = useAppointments("upcoming");
  const completed = useAppointments("completed", 1, 5);
  const notifications = useNotifications(1, 3);
  const patients = usePatients();
  if (!me) return null;

  const affected = upcoming.data?.items.filter((item) => item.needs_action_reason) ?? [];
  const next = upcoming.data?.items.find((item) => !item.needs_action_reason);
  const counts = upcoming.data?.counts;
  const toReview = completed.data?.items.find((item) => item.can_review);
  return (
    <div className="flex flex-col gap-5">
      <div>
        <p className="text-sm text-ink-muted">Xin chào,</p>
        <h1 className="text-2xl font-bold lg:text-3xl">{me.full_name}</h1>
      </div>
      {me.booking_locked_until && (now === null || Date.parse(me.booking_locked_until) > now) && (
        <Alert tone="warning" title="Tài khoản đang tạm khóa đặt lịch">
          Khóa tới {formatDateTime(me.booking_locked_until)} do vắng mặt nhiều lần. Bạn vẫn xem và hủy lịch được. Cần hỗ trợ, gọi 1900 0000.
        </Alert>
      )}

      {upcoming.isPending && <Skeleton className="h-52 rounded-lg" />}
      {upcoming.isLoadingError && <ErrorState error={upcoming.error} retrying={upcoming.isFetching} onRetry={() => void upcoming.refetch()} className="rounded-lg border border-line bg-surface" />}
      {affected.map((item) => (
        <AffectedNotice key={item.code} appointment={item} named />
      ))}
      {next && <NextVisitCard appointment={next} />}
      {upcoming.data?.items.length === 0 && (
        <EmptyState
          icon={CalendarPlus}
          className="rounded-lg border border-line bg-surface shadow-xs"
          title="Bạn chưa có lịch hẹn sắp tới"
          description="Chọn bác sĩ, ngày và giờ còn trống. Đặt lịch không mất phí."
          action={
            <Button asChild>
              <Link href="/dat-lich">Đặt lịch khám</Link>
            </Button>
          }
        />
      )}

      <nav aria-label="Việc hay làm">
        <ul className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {actions.map(({ href, icon: Icon, label }) => (
            <li key={href}>
              <Link href={href} className="group flex h-full items-center gap-3 rounded-16 border border-line bg-surface p-4 text-sm font-semibold shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-md max-sm:flex-col max-sm:items-start">
                <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-md bg-primary-50 text-primary-600 transition-colors group-hover:bg-primary-600 group-hover:text-on-primary">
                  <Icon className="size-5" />
                </span>
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>

      {counts && (
        <dl className="grid grid-cols-3 divide-x divide-line rounded-lg border border-line bg-surface py-4 text-center shadow-xs">
          {[
            { label: "Sắp tới", value: counts.upcoming },
            { label: "Đã khám", value: counts.completed },
            { label: "Đã hủy", value: counts.cancelled },
          ].map(({ label, value }) => (
            <div key={label} className="flex flex-col-reverse">
              <dt className="text-13 text-ink-muted">{label}</dt>
              <dd className="text-2xl font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      )}

      {toReview && (
        <section aria-label="Lịch chờ đánh giá" className="flex flex-col gap-4 rounded-lg border border-accent-100 bg-accent-50 p-5 sm:flex-row sm:items-center lg:px-6">
          <DoctorAvatar doctor={toReview.doctor} size="md" className="size-14" />
          <div className="min-w-0 flex-1">
            <h2 className="font-semibold">Buổi khám với {toReview.doctor.display_name} thế nào?</h2>
            <p className="mt-0.5 text-sm text-ink-muted">
              {formatDateLong(toReview.starts_at)} · {toReview.patient.full_name}
            </p>
          </div>
          <Button asChild variant="accent">
            <Link href={`${appointmentPath(toReview.code)}/danh-gia`}>
              <Star aria-hidden />
              Viết đánh giá
            </Link>
          </Button>
        </section>
      )}

      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-2">
        <Panel title="Thông báo mới" link={{ href: "/tai-khoan/thong-bao", label: "Xem tất cả" }} query={notifications}>
          {notifications.data?.items.length === 0 ? (
            <EmptyState icon={Bell} className="py-8" title="Chưa có thông báo" />
          ) : (
            <ul className="divide-y divide-line border-t border-line">
              {notifications.data?.items.map((item) => (
                <li key={item.id}>
                  <NotificationRow item={item} now={now} compact />
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Panel title="Hồ sơ người khám" link={{ href: "/tai-khoan/ho-so", label: "Quản lý" }} query={patients}>
          {patients.data?.items.length === 0 ? (
            <EmptyState icon={Users} className="py-8" title="Chưa có hồ sơ nào" description="Thêm hồ sơ để đặt lịch nhanh hơn." />
          ) : (
            <ul className="divide-y divide-line border-t border-line">
              {patients.data?.items.map((patient) => (
                <li key={patient.id} className="flex items-center gap-4 px-5 py-3.5 lg:px-6">
                  <Avatar name={patient.full_name} className="size-10" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold">{patient.full_name}</span>
                    <span className="block text-13 text-ink-muted">
                      {relationLabels[patient.relation]} · {patient.age} tuổi
                    </span>
                  </span>
                  {patient.upcoming_count > 0 && <span className="text-13 font-medium text-primary-700">{patient.upcoming_count} lịch sắp tới</span>}
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  );
}
