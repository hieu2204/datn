import { Calendar, Check, CircleCheck, FileCheck, MessageCircle, Search, ShieldCheck, Timer, type LucideIcon } from "lucide-react";
import Image from "next/image";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import motion from "../motion.module.css";
import { loadHospital } from "../data";
import { Reveal } from "../reveal";

function Step({ index, icon: Icon, title, text, children }: { index: number; icon: LucideIcon; title: string; text: string; children: ReactNode }) {
  return (
    <li className="group flex flex-col border-t-2 border-line pt-6 transition-colors duration-300 hover:border-primary-600">
      <p className="flex items-center gap-2.5 text-sm text-ink-muted">
        <span aria-hidden className="flex size-8 items-center justify-center rounded-8 bg-primary-50 text-primary-600">
          <Icon className="size-4.5" />
        </span>
        Bước {index}
      </p>
      <h3 className="mt-4 text-lg font-semibold">{title}</h3>
      <p className="mt-2 text-sm text-ink-muted">{text}</p>
      {/* Hình minh họa thao tác, không phải nút bấm. */}
      <div aria-hidden className="mt-5 rounded-16 bg-muted p-4 text-13">
        {children}
      </div>
    </li>
  );
}

const pill = "inline-flex h-8 items-center rounded-full bg-surface px-3.5 font-medium shadow-xs";

export async function BookingSteps() {
  const { data } = await loadHospital();
  const hold = data ? `${data.policies.hold_minutes} phút` : "ít phút";
  return (
    <Reveal as="ol" stagger className="grid grid-cols-1 gap-8 md:grid-cols-3 lg:gap-10">
      <Step index={1} icon={Search} title="Chọn khoa hoặc hỏi trợ lý" text="Tìm theo chuyên khoa, tên bác sĩ, hoặc mô tả triệu chứng để trợ lý AI gợi ý khoa phù hợp.">
        <p className="rounded-full bg-surface px-4 py-2 text-ink-muted shadow-xs">Hay đau ngực khi leo cầu thang…</p>
        <p className="mt-2.5 flex gap-2">
          <span className={cn(pill, "bg-primary-600 text-on-primary")}>Khoa Tim mạch</span>
          <span className={pill}>Xem bác sĩ</span>
        </p>
      </Step>
      <Step index={2} icon={Calendar} title="Chọn giờ còn trống" text={`Lịch trống cập nhật theo thời gian thực. Giờ bạn chọn được giữ ${hold} để bạn xác nhận.`}>
        <p className="text-ink-muted">Buổi sáng</p>
        <p className="mt-2.5 flex flex-wrap gap-2 tabular-nums">
          {["08:30", "09:00", "09:30", "10:30"].map((time) => (
            <span key={time} className={cn(pill, time === "09:00" && "bg-primary-600 text-on-primary")}>
              {time}
            </span>
          ))}
        </p>
      </Step>
      <Step index={3} icon={Check} title="Nhận xác nhận qua email" text="Mã lịch hẹn gửi ngay vào email. Hệ thống nhắc bạn trước giờ khám 24 giờ và 2 giờ.">
        <p className="flex items-center gap-3 py-1.5">
          <CircleCheck className="size-9 shrink-0 text-success" strokeWidth={1.75} />
          <span>
            <span className="block text-sm font-semibold text-success">Đặt lịch thành công</span>
            <span className="block text-ink-muted">Mã lịch hẹn và mã QR check-in</span>
          </span>
        </p>
      </Step>
    </Reveal>
  );
}

export async function BeforeVisit() {
  const { data } = await loadHospital();
  const items = [
    "Xem trước phí khám và địa điểm",
    data ? `Giữ giờ đã chọn trong ${data.policies.hold_minutes} phút` : "Giữ giờ đã chọn trong lúc xác nhận",
    "Mở mã QR để làm thủ tục tại quầy",
  ];
  return (
    <section aria-labelledby="truoc-khi-kham" className="bg-primary-50">
      <div className="container-page grid grid-cols-1 items-center gap-8 py-12 lg:grid-cols-[1.05fr_1fr] lg:gap-20 lg:py-20">
        <div className="relative aspect-16/10 overflow-hidden rounded-lg rounded-tr-[6rem] shadow-md lg:rounded-tr-[10rem]">
          <Image src="/images/facility/lobby.webp" alt="Sảnh tiếp đón của bệnh viện, ảnh minh họa" fill sizes="(min-width: 1024px) 45vw, 100vw" className={cn("object-cover dark:brightness-85", motion.drift)} />
        </div>
        <Reveal>
          <h2 id="truoc-khi-kham" className="text-2xl font-bold lg:text-4xl">
            Trước khi đến khám
          </h2>
          <ol className="mt-6 lg:mt-8">
            {items.map((item, index) => (
              <li key={item} className="flex items-center gap-6 border-b border-primary-100 py-5 text-lg last:border-b-0">
                <span aria-hidden className="text-xl font-bold text-primary-600 tabular-nums">
                  0{index + 1}
                </span>
                {item}
              </li>
            ))}
          </ol>
        </Reveal>
      </div>
    </section>
  );
}

export async function Commitments() {
  const { data } = await loadHospital();
  const hold = data ? ` ${data.policies.hold_minutes} phút` : "";
  const items = [
    { icon: FileCheck, title: "Hồ sơ bác sĩ rõ ràng", text: "Học vị, kinh nghiệm và chuyên môn sâu được công khai trước khi bạn đặt lịch." },
    { icon: Timer, title: `Giữ chỗ${hold}, minh bạch`, text: "Bạn luôn thấy thời gian còn lại; hết giờ, khung giờ tự mở lại cho người khác." },
    { icon: ShieldCheck, title: "Thông tin được che bớt", text: "Số điện thoại và thẻ BHYT hiển thị che một phần, chỉ dùng cho mục đích khám." },
    { icon: MessageCircle, title: "AI có nguồn, có giới hạn", text: "Trợ lý chỉ đề xuất và trích nguồn. Không chẩn đoán, không tự đặt thay bạn." },
  ];
  return (
    <Reveal as="ul" stagger className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
      {items.map(({ icon: Icon, title, text }) => (
        <li key={title} className="group rounded-lg border border-line bg-surface p-6 shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-1 hover:border-primary-200 hover:shadow-md">
          <span aria-hidden className="flex size-12 items-center justify-center rounded-16 bg-primary-50 text-primary-600 transition-colors duration-(--duration-card) ease-out group-hover:bg-primary-600 group-hover:text-on-primary">
            <Icon className="size-6" strokeWidth={1.75} />
          </span>
          <h3 className="mt-5 text-lg font-semibold">{title}</h3>
          <p className="mt-2 text-sm text-ink-muted">{text}</p>
        </li>
      ))}
    </Reveal>
  );
}
