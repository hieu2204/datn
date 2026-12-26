"use client";

import { ArrowRight, ChevronRight, LockKeyhole, MapPin, TriangleAlert, Wallet } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import type { ChatAction, ChatCard, Day, EmergencyData } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDateLong, formatDayMonth, formatMoney, formatTime, formatWeekday, formatWeekdayNumber } from "@/lib/format";
import { dayStatusShortLabels } from "@/lib/labels";
import { telHref } from "@/lib/site";
import { AppointmentCard } from "@/components/domain/appointment";
import { DeptIcon } from "@/components/domain/dept-icon";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { Rating } from "@/components/domain/rating";
import { SlotChips } from "@/components/domain/slot-grid";
import { Button } from "@/components/ui/button";
import { Chip } from "@/components/ui/chip";
import { EmergencyCallButtons } from "@/features/booking/emergency-calls";
import { LoginDialog } from "@/features/booking/login-dialog";
import { BookingCard } from "./booking-card";

export interface CardContext {
  conversationId: string | null;
  /** Thẻ nằm ở lượt cuối cùng. */
  isLast: boolean;
  /** Đang có lượt chạy: tạm khóa mọi nút gửi tin. */
  busy: boolean;
  locked: boolean;
  triageOpen: boolean;
  send: (text: string, action: ChatAction) => void;
  onSignedIn: () => void;
}

const shell = "animate-fade-in rounded-lg border border-line bg-surface p-4 shadow-sm sm:p-5";
const slotText = (startsAt: string) => `${formatTime(startsAt)} ${formatWeekday(startsAt)} ${formatDayMonth(startsAt)}`;

function SlotsCard({ card, context }: { card: Extract<ChatCard, { type: "slots" }>; context: CardContext }) {
  const { doctor, days } = card;
  const [picked, setPicked] = useState<string | null>(null);
  const day: Day | undefined = days.find(({ date }) => date === picked) ?? days.find(({ slots }) => slots.length > 0) ?? days[0];
  const disabled = context.busy || context.locked;
  return (
    <section role="group" aria-label={`Giờ trống của ${doctor.display_name}`} className={shell}>
      <div className="flex items-center gap-3">
        <DoctorAvatar doctor={doctor} size="md" />
        <div className="min-w-0">
          <p className="font-semibold">
            {doctor.display_name} · Khoa {doctor.department.name}
          </p>
          <p className="mt-0.5 flex items-start gap-1.5 text-13 text-ink-muted">
            <Wallet aria-hidden className="mt-0.5 size-4 shrink-0" />
            Phí khám {formatMoney(doctor.fee)} · {doctor.room}
          </p>
        </div>
      </div>
      <div role="group" aria-label="Chọn ngày" className="-mx-1 mt-4 flex gap-2 overflow-x-auto px-1 py-1 scrollbar-none">
        {days.map((item) => (
          <Chip key={item.date} selected={item.date === day?.date} disabled={item.status !== "open"} onClick={() => setPicked(item.date)}>
            {formatWeekdayNumber(item.weekday, "short")} {formatDayMonth(item.date)}
            {item.status !== "open" && ` · ${dayStatusShortLabels[item.status]}`}
          </Chip>
        ))}
      </div>
      <fieldset disabled={disabled} className="mt-3 disabled:opacity-60 disabled:**:[button]:cursor-not-allowed">
        <SlotChips
          slots={(day?.slots ?? []).map(({ starts_at: startsAt, time }) => ({ doctor_id: doctor.id, starts_at: startsAt, time }))}
          empty="Ngày này không còn giờ trống."
          onSelect={(slot) => context.send(`Đặt ${slotText(slot.starts_at)} với ${doctor.display_name}`, { type: "select_slot", doctor_id: doctor.id, starts_at: slot.starts_at, replace: false })}
        />
      </fieldset>
      <p className="mt-3 flex flex-wrap items-center justify-between gap-2 text-13 text-ink-muted">
        {context.locked ? "Cuộc trò chuyện này không đặt lịch được." : "Chọn một giờ, hệ thống sẽ giữ chỗ cho bạn."}
        <Link href={`/dat-lich?buoc=2&bac-si=${doctor.id}`} className="touch-target rounded-sm font-medium text-primary-700 hover:underline">
          Xem đủ lịch
        </Link>
      </p>
    </section>
  );
}

function DoctorsCard({ card, context }: { card: Extract<ChatCard, { type: "doctors" }>; context: CardContext }) {
  const disabled = context.busy || context.locked;
  return (
    <ul className="flex flex-col gap-3">
      {card.items.map((doctor) => {
        const next = doctor.next_slots.slice(0, 3);
        return (
          <li key={doctor.id} className={cn(shell, "transition-[border-color,box-shadow] duration-(--duration-card) ease-out hover:border-primary-200 hover:shadow-md")}>
            <div className="flex items-center gap-3">
              <DoctorAvatar doctor={doctor} size="md" />
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-center gap-x-3 font-semibold">
                  {doctor.display_name}
                  <Rating value={doctor.rating} count={doctor.review_count} className="font-normal" />
                </p>
                <p className="mt-0.5 text-13 text-ink-muted">
                  {doctor.department.name} · {doctor.years_experience} năm kinh nghiệm · {formatMoney(doctor.fee)}
                </p>
              </div>
            </div>
            <fieldset disabled={disabled} className="mt-3 flex flex-wrap items-center gap-2 disabled:opacity-60">
              {next.length > 0 && <span className="w-full text-13 text-ink-muted">Sớm nhất {formatDateLong(next[0]?.starts_at ?? "")}</span>}
              <SlotChips
                slots={next}
                empty="Chưa có giờ trống trong 7 ngày tới."
                onSelect={(slot) => context.send(`Đặt ${slotText(slot.starts_at)} với ${doctor.display_name}`, { type: "select_slot", doctor_id: doctor.id, starts_at: slot.starts_at, replace: false })}
              />
              <Button variant="soft" size="sm" className="max-lg:h-11" onClick={() => context.send(`Xem giờ trống của ${doctor.display_name}`, { type: "select_doctor", doctor_id: doctor.id })}>
                Xem thêm giờ
              </Button>
            </fieldset>
          </li>
        );
      })}
    </ul>
  );
}

function DepartmentsCard({ card, context }: { card: Extract<ChatCard, { type: "departments" }>; context: CardContext }) {
  return (
    <ul className="flex flex-col gap-2.5">
      {card.items.map((department) => (
        <li key={department.id}>
          <button
            type="button"
            disabled={context.busy || context.locked}
            data-testid={`ai-dept-${department.id}`}
            onClick={() => context.send(`Tìm bác sĩ khoa ${department.name}`, { type: "select_department", department_id: department.id })}
            className={cn(shell, "group flex w-full items-center gap-3 text-left transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out enabled:hover:-translate-y-0.5 enabled:hover:border-primary-400 enabled:hover:shadow-md disabled:cursor-not-allowed disabled:opacity-60")}
          >
            <DeptIcon id={department.id} />
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">Khoa {department.name}</span>
              <span className="block text-13 text-ink-muted">{department.reason}</span>
              <span className="mt-0.5 flex items-center gap-1.5 text-13 text-ink-muted">
                <MapPin aria-hidden className="size-3.5" />
                {department.location}
              </span>
            </span>
            <ChevronRight aria-hidden className="size-5 shrink-0 text-ink-muted transition-transform group-hover:translate-x-0.5" />
          </button>
        </li>
      ))}
    </ul>
  );
}

function TriageCard({ card, context }: { card: Extract<ChatCard, { type: "triage" }>; context: CardContext }) {
  const active = context.isLast && context.triageOpen && !context.busy;
  return (
    <section role="group" aria-label="Câu hỏi an toàn" className="animate-fade-in rounded-lg border border-warning bg-warning-bg p-4 shadow-sm sm:p-5">
      <p className="flex items-start gap-3">
        <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-warning" />
        <span className="font-medium">{card.question}</span>
      </p>
      <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
        {card.options.map(({ value, label }) => (
          <Button
            key={value}
            size="lg"
            variant={value === "yes" ? "danger" : "secondary"}
            disabled={!active}
            data-testid={`ai-triage-${value}`}
            onClick={() => context.send(label, { type: "triage_answer", value })}
            className="h-auto min-h-12 py-2.5 text-sm whitespace-normal"
          >
            {label}
          </Button>
        ))}
      </div>
    </section>
  );
}

function LoginCard({ card, context }: { card: Extract<ChatCard, { type: "login" }>; context: CardContext }) {
  const [open, setOpen] = useState(false);
  return (
    <section role="group" aria-label="Cần đăng nhập" className={cn(shell, "flex flex-col gap-4 sm:flex-row sm:items-center")}>
      <span aria-hidden className="flex size-11 shrink-0 items-center justify-center rounded-md bg-primary-50 text-primary-600">
        <LockKeyhole className="size-5.5" strokeWidth={1.75} />
      </span>
      <p className="flex-1 text-sm">{card.message}</p>
      <Button disabled={context.busy || !context.isLast} onClick={() => setOpen(true)}>
        Đăng nhập
      </Button>
      <LoginDialog
        open={open}
        onOpenChange={setOpen}
        onSuccess={() => {
          setOpen(false);
          context.onSignedIn();
        }}
      />
    </section>
  );
}

function HoldExistsCard({ card, context }: { card: Extract<ChatCard, { type: "hold_exists" }>; context: CardContext }) {
  const { hold, wanted } = card;
  const disabled = context.busy || !context.isLast;
  return (
    <section role="group" aria-label="Bạn đang giữ một giờ khác" className={shell}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold">Bạn đang giữ một giờ khác</p>
        <HoldCountdown expiresAt={hold.expires_at} appearance="badge" />
      </div>
      <dl className="mt-3 grid gap-2.5 text-sm sm:grid-cols-2">
        <div className="rounded-md bg-subtle p-3">
          <dt className="text-13 text-ink-muted">Đang giữ</dt>
          <dd className="font-semibold">{slotText(hold.starts_at)}</dd>
          <dd className="text-13 text-ink-muted">{hold.doctor.display_name}</dd>
        </div>
        <div className="rounded-md bg-primary-50 p-3">
          <dt className="text-13 text-ink-muted">Muốn đổi sang</dt>
          <dd className="font-semibold">{slotText(wanted.starts_at)}</dd>
        </div>
      </dl>
      <div className="mt-4 flex flex-col gap-2.5 sm:flex-row">
        <Button disabled={disabled} onClick={() => context.send(`Chuyển sang giữ ${slotText(wanted.starts_at)}`, { type: "select_slot", doctor_id: wanted.doctor_id, starts_at: wanted.starts_at, replace: true })}>
          Chuyển sang giờ mới
        </Button>
        {!hold.for_appointment_code && (
          <Button variant="secondary" disabled={disabled} onClick={() => context.send(`Tiếp tục với ${slotText(hold.starts_at)}`, { type: "select_slot", doctor_id: hold.doctor.id, starts_at: hold.starts_at, replace: false })}>
            Tiếp tục với giờ đang giữ
          </Button>
        )}
      </div>
    </section>
  );
}

function AppointmentsCard({ card }: { card: Extract<ChatCard, { type: "appointments" }> }) {
  return (
    <div className="flex animate-fade-in flex-col gap-3">
      <h2 className="sr-only">Lịch hẹn của bạn</h2>
      {card.items.map((appointment) => (
        <AppointmentCard
          key={appointment.code}
          appointment={appointment}
          actions={
            <>
              <Button size="sm" variant="secondary" asChild className="max-lg:h-11">
                <Link href={`/tai-khoan/lich-hen/${appointment.code}`}>Chi tiết</Link>
              </Button>
              {appointment.can_reschedule && (
                <Button size="sm" variant="ghost" asChild className="max-lg:h-11">
                  <Link href={`/tai-khoan/lich-hen/${appointment.code}/doi-lich`}>Đổi lịch</Link>
                </Button>
              )}
            </>
          }
        />
      ))}
      <Link href="/tai-khoan/lich-hen" className="group inline-flex w-fit items-center gap-1.5 rounded-sm text-sm font-semibold text-primary-700">
        Xem tất cả lịch của tôi
        <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-1" />
      </Link>
    </div>
  );
}

export function CardView({ card, context }: { card: ChatCard; context: CardContext }): ReactNode {
  switch (card.type) {
    case "departments":
      return <DepartmentsCard card={card} context={context} />;
    case "doctors":
      return <DoctorsCard card={card} context={context} />;
    case "slots":
      return <SlotsCard card={card} context={context} />;
    case "booking":
      return (
        <BookingCard
          card={card}
          conversationId={context.conversationId}
          locked={context.locked}
          triageOpen={context.triageOpen}
          busy={context.busy}
          onChangeTime={() => context.send(`Xem giờ khác của ${card.hold.doctor.display_name}`, { type: "select_doctor", doctor_id: card.hold.doctor.id })}
        />
      );
    case "appointments":
      return <AppointmentsCard card={card} />;
    case "triage":
      return <TriageCard card={card} context={context} />;
    case "login":
      return <LoginCard card={card} context={context} />;
    case "hold_exists":
      return context.locked ? null : <HoldExistsCard card={card} context={context} />;
  }
}

/** Khối cấp cứu: thay cho mọi thẻ đặt lịch của lượt. */
export function EmergencyBlock({ data }: { data: EmergencyData }) {
  return (
    <section role="alert" data-testid="ai-emergency" className="scroll-mt-22 animate-pop-in rounded-lg border-2 border-danger bg-danger-bg p-5 shadow-md sm:p-6">
      <h2 className="flex items-center gap-3 text-xl font-bold text-danger">
        <span aria-hidden className="flex size-9 shrink-0 items-center justify-center rounded-8 bg-surface">
          <TriangleAlert className="size-5" />
        </span>
        {data.title}
      </h2>
      <p className="mt-2">{data.message}</p>
      <ul className="mt-3 flex list-disc flex-col gap-1.5 pl-5 marker:text-danger">
        {data.steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ul>
      <div className="mt-5 flex flex-col gap-2.5 sm:flex-row">
        <EmergencyCallButtons calls={data.calls} size="lg" />
        <Button variant="ghost" size="lg" asChild>
          <a href={telHref(data.hotline)}>Hotline {data.hotline}</a>
        </Button>
      </div>
      <p className="mt-4 text-13 text-ink-muted">Trợ lý không đặt lịch khám thường khi có dấu hiệu khẩn cấp.</p>
    </section>
  );
}
