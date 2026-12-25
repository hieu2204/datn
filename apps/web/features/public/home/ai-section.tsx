import { ArrowRight, MessageCircle } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/cn";
import { formatDateLong, formatMoney, formatWeekday } from "@/lib/format";
import { bookingPath, DoctorAvatar } from "@/components/domain/doctor-card";
import { SlotChips } from "@/components/domain/slot-grid";
import { AiMark } from "@/components/layout/logo";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import motion from "../motion.module.css";
import { loadFeaturedDoctors } from "./doctors-section";

/** Đoạn hội thoại mẫu, nhưng bác sĩ và giờ trống là dữ liệu đang có nên bấm vào đặt được. */
export async function SampleChat() {
  const { data } = await loadFeaturedDoctors();
  const doctor = data?.[0];
  const firstSlot = doctor?.next_slots[0];
  if (!doctor || !firstSlot) return null;
  return (
    <div className={cn("rounded-2xl bg-page p-5 text-ink shadow-lg lg:p-7", motion.rise)}>
      <div className="flex items-center justify-between border-b border-line pb-4">
        <p className="flex items-center gap-2.5 text-lg font-semibold">
          <AiMark />
          An Tâm AI
        </p>
        <Badge tone="outline">Hội thoại mẫu</Badge>
      </div>
      <p className="mt-5 ml-auto w-fit max-w-[85%] rounded-16 rounded-br-sm bg-primary-600 px-4 py-3 text-sm font-medium text-on-primary">
        {formatWeekday(firstSlot.starts_at)} này có bác sĩ {doctor.department.name} nào còn lịch không?
      </p>
      <p className="mt-5 text-sm">Bác sĩ {doctor.name} còn các giờ sau. Bạn muốn chọn giờ nào?</p>
      <div className="mt-4 rounded-16 border border-line bg-surface p-4 shadow-xs lg:p-5">
        <div className="flex items-center gap-3.5">
          <DoctorAvatar doctor={doctor} size="md" />
          <div className="min-w-0">
            <p className="font-semibold">{doctor.display_name}</p>
            <p className="text-13 text-ink-muted">
              {formatDateLong(firstSlot.starts_at)} · {formatMoney(doctor.fee)}
            </p>
          </div>
        </div>
        <SlotChips slots={doctor.next_slots.slice(0, 3)} hrefFor={(slot) => bookingPath(doctor.id, slot.starts_at)} className="mt-4 *:flex-1 [&_a]:w-full" />
      </div>
    </div>
  );
}

export function AiIntro() {
  return (
    <div>
      <p className="eyebrow flex items-center gap-2.5">
        <MessageCircle aria-hidden className="size-4.5" />
        An Tâm AI
      </p>
      <h2 id="ai-title" className="mt-5 text-3xl font-bold lg:text-5xl">
        Từ một câu hỏi <span className="block text-on-dark-muted">đến một lịch hẹn.</span>
      </h2>
      <p className="mt-5 max-w-md text-on-dark-muted">
        Tìm bác sĩ theo thời gian bạn rảnh. Trợ lý gợi ý giờ khám để bạn xem lại; lịch chỉ được đặt khi chính bạn bấm Xác nhận.
      </p>
      <Button asChild variant="on-dark" size="lg" className="group mt-8">
        <Link href="/tro-ly">
          Trò chuyện với An Tâm AI
          <ArrowRight aria-hidden className="transition-transform group-hover:translate-x-1" />
        </Link>
      </Button>
    </div>
  );
}
