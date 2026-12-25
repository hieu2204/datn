"use client";

import { ArrowLeft, Building2, Calendar, Clock, FileText, MapPin, Shield, Stethoscope, User, Wallet, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import type { Hold, Patient } from "@/lib/api/types";
import { formatDate, formatDateLong, formatMoney, formatTime } from "@/lib/format";
import { relationLabels } from "@/lib/labels";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { InfoList } from "@/components/ui/info-list";
import { Skeleton } from "@/components/ui/skeleton";
import { BookingError } from "./hold-ui";
import { ActionBar, StepCard } from "./layout";
import { useHospital } from "./queries";

interface BlockProps {
  title: string;
  editLabel: string;
  onEdit: () => void;
  items: { icon: LucideIcon; label: string; value: ReactNode }[];
  lead?: ReactNode;
}

function ReviewBlock({ title, editLabel, onEdit, items, lead }: BlockProps) {
  return (
    <section aria-label={title} className="rounded-md bg-surface p-4 max-lg:border max-lg:border-line max-lg:shadow-xs sm:p-5 lg:bg-subtle">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="font-semibold">{title}</h3>
        <button type="button" onClick={onEdit} aria-label={editLabel} className="touch-target rounded-sm text-sm font-medium text-primary-700 hover:underline">
          Sửa
        </button>
      </div>
      {lead}
      <InfoList items={items} />
    </section>
  );
}

interface StepReviewProps {
  hold: Hold;
  patient: Patient;
  reason: string;
  useBhyt: boolean;
  remindEmail: boolean;
  policyAccepted: boolean;
  policyError: boolean;
  error: unknown;
  submitting: boolean;
  onRemindEmail: (value: boolean) => void;
  onPolicy: (value: boolean) => void;
  onEditTime: () => void;
  onEditPatient: () => void;
  onConfirm: () => void;
}

export function StepReview(props: StepReviewProps) {
  const { hold, patient, reason, useBhyt, submitting } = props;
  const { doctor } = hold;
  return (
    <StepCard>
      <h2 className="mb-4 text-lg font-semibold lg:text-xl">Kiểm tra lại thông tin</h2>
      <fieldset disabled={submitting} className="flex flex-col gap-4">
        <ReviewBlock
          title="Lịch khám"
          editLabel="Sửa lịch khám"
          onEdit={props.onEditTime}
          lead={
            <div className="mb-4 flex items-center gap-3 border-b border-line pb-4">
              <DoctorAvatar doctor={doctor} size="md" />
              <p className="min-w-0">
                <span className="block text-xl font-bold tabular-nums">{formatTime(hold.starts_at)}</span>
                <span className="block text-sm text-ink-muted">{formatDateLong(hold.starts_at)}</span>
              </p>
            </div>
          }
          items={[
            { icon: Stethoscope, label: "Bác sĩ", value: doctor.display_name },
            { icon: Building2, label: "Chuyên khoa", value: doctor.department.name },
            { icon: Clock, label: "Thời gian", value: `${formatTime(hold.starts_at)} – ${formatTime(hold.ends_at)}` },
            { icon: MapPin, label: "Địa điểm", value: doctor.room },
          ]}
        />
        <ReviewBlock
          title="Người đi khám"
          editLabel="Sửa người đi khám"
          onEdit={props.onEditPatient}
          items={[
            { icon: User, label: "Họ tên", value: `${patient.full_name} (${relationLabels[patient.relation].toLocaleLowerCase("vi")})` },
            { icon: Calendar, label: "Ngày sinh", value: formatDate(patient.dob) },
            { icon: Shield, label: "BHYT", value: useBhyt ? `${patient.bhyt_masked ?? "Mang thẻ khi đến"} (khám BHYT)` : "Không dùng" },
            { icon: FileText, label: "Lý do khám", value: reason.trim() || <span className="font-normal text-ink-muted">Không ghi</span> },
          ]}
        />
        <ReviewBlock
          title="Chi phí dự kiến"
          editLabel="Sửa hình thức khám"
          onEdit={props.onEditPatient}
          items={[
            { icon: Wallet, label: "Phí khám", value: formatMoney(hold.fee) },
            { icon: Shield, label: "BHYT chi trả", value: useBhyt ? "Theo mức hưởng" : "Không áp dụng" },
            { icon: Wallet, label: "Thanh toán", value: "Tại quầy khi đến khám" },
          ]}
        />
        <div className="flex flex-col lg:gap-2">
          <Checkbox label="Nhận email nhắc lịch trước 24 giờ và 2 giờ" checked={props.remindEmail} onCheckedChange={props.onRemindEmail} />
          <Checkbox
            label={
              <>
                Tôi đã đọc{" "}
                <Link href="/dieu-khoan" target="_blank" className="font-medium text-primary-700 underline-offset-4 hover:underline">
                  chính sách đổi, hủy lịch
                </Link>
              </>
            }
            checked={props.policyAccepted}
            onCheckedChange={props.onPolicy}
            aria-invalid={props.policyError || undefined}
            data-testid="accept-policy"
          />
          {props.policyError && (
            <p role="alert" className="text-13 text-danger">
              Hãy đánh dấu ô này để xác nhận đặt lịch.
            </p>
          )}
        </div>
        {Boolean(props.error) && <BookingError error={props.error} onChangeTime={props.onEditTime} onChangePatient={props.onEditPatient} />}
      </fieldset>
      <ActionBar
        back={
          <Button variant="ghost" size="lg" disabled={submitting} onClick={props.onEditPatient} className="max-lg:px-3">
            <ArrowLeft aria-hidden />
            <span className="max-lg:sr-only">Quay lại</span>
          </Button>
        }
      >
        <Button size="lg" loading={submitting} onClick={props.onConfirm} data-testid="confirm-booking" className="flex-1 lg:flex-none">
          {submitting ? "Đang đặt lịch" : "Xác nhận đặt lịch"}
        </Button>
      </ActionBar>
    </StepCard>
  );
}

export function PolicyAside() {
  const policies = useHospital()?.policies;
  if (!policies) return <Skeleton className="h-56 rounded-lg" />;
  const { no_show_lock: lock } = policies;
  const rules = [
    `Đổi lịch tối đa ${policies.max_reschedules} lần cho mỗi lịch hẹn`,
    `Đổi hoặc hủy trước giờ khám ít nhất ${policies.change_cancel_min_hours} tiếng`,
    `Quá ${policies.no_show_after_minutes} phút không check-in, lịch chuyển sang Vắng mặt`,
    `Vắng mặt ${lock.count} lần trong ${lock.window_days} ngày, tài khoản tạm khóa đặt online ${lock.lock_days} ngày`,
  ];
  return (
    <section aria-labelledby="policy-heading" className="rounded-lg border border-line bg-surface p-5 shadow-sm lg:p-6">
      <h2 id="policy-heading" className="text-lg font-semibold">
        Chính sách đổi, hủy lịch
      </h2>
      <ul className="mt-3 flex list-disc flex-col gap-2.5 pl-4.5 text-sm marker:text-primary-600">
        {rules.map((rule) => (
          <li key={rule}>{rule}</li>
        ))}
      </ul>
    </section>
  );
}
