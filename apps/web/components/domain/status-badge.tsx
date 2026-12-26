import { Badge, type BadgeTone } from "@/components/ui/badge";
import { appointmentStatusLabels, chatEngineLabels, kbStatusLabels, reviewStatusLabels, triageLevelLabels } from "@/lib/labels";
import type { AppointmentStatus, ChatEngine, KbStatus, ReviewStatus, TriageLevel } from "@/lib/api/types";

const appointmentTones: Record<AppointmentStatus, BadgeTone> = {
  confirmed: "primary",
  checked_in: "teal",
  in_progress: "warning",
  completed: "success",
  cancelled: "danger",
  no_show: "neutral",
};

const reviewTones: Record<ReviewStatus, BadgeTone> = { pending: "warning", approved: "success", hidden: "neutral" };
const kbTones: Record<KbStatus, BadgeTone> = { approved: "success", needs_check: "warning", unreviewed: "neutral" };
const triageTones: Record<TriageLevel, BadgeTone> = { normal: "neutral", yellow: "warning", red: "danger" };

/** `affected`: bệnh viện đổi lịch làm việc sau khi đã đặt, ghi "Đã xác nhận" lúc này sẽ gây hiểu nhầm. */
export function StatusBadge({ status, affected = false, className }: { status: AppointmentStatus; affected?: boolean; className?: string }) {
  const waiting = affected && status === "confirmed";
  return (
    <Badge tone={waiting ? "warning" : appointmentTones[status]} className={className}>
      {waiting ? "Cần đổi lịch" : appointmentStatusLabels[status]}
    </Badge>
  );
}

export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  return <Badge tone={reviewTones[status]}>{reviewStatusLabels[status]}</Badge>;
}

export function KbStatusBadge({ status }: { status: KbStatus }) {
  return <Badge tone={kbTones[status]}>{kbStatusLabels[status]}</Badge>;
}

export function TriageBadge({ level }: { level: TriageLevel }) {
  return <Badge tone={triageTones[level]}>{triageLevelLabels[level]}</Badge>;
}

/** Nhãn "Chế độ cơ bản" / "Claude" của khung chat. */
export function EngineBadge({ engine }: { engine: ChatEngine }) {
  return (
    <Badge tone={engine === "claude" ? "teal" : "neutral"} data-testid="ai-mode-badge">
      {chatEngineLabels[engine]}
    </Badge>
  );
}
