import { ArrowRight, BookOpen, Calendar, Clock, MapPin } from "lucide-react";
import Link from "next/link";
import { Reveal } from "../reveal";

const shortcuts = [
  { href: "/dat-lich", icon: Calendar, label: "Đặt lịch khám", hint: "Chọn bác sĩ và giờ khám" },
  { href: "/tai-khoan/lich-hen", icon: Clock, label: "Lịch hẹn của tôi", hint: "Xem mã QR, đổi hoặc hủy lịch" },
  { href: "/bang-gia", icon: BookOpen, label: "Bảng giá dịch vụ", hint: "Tra cứu phí trước khi khám" },
  { href: "/ho-tro#lien-he", icon: MapPin, label: "Liên hệ bệnh viện", hint: "Xem địa chỉ và giờ làm việc" },
];

export function Shortcuts() {
  return (
    <nav aria-label="Lối tắt" className="bg-primary-50">
      <Reveal as="ul" stagger className="container-page grid grid-cols-2 gap-3 py-5 lg:grid-cols-4 lg:gap-4 lg:py-6">
        {shortcuts.map(({ href, icon: Icon, label, hint }) => (
          <li key={href}>
            <Link
              href={href}
              className="group flex h-full flex-col rounded-16 border border-transparent p-4 transition-[background-color,border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-0.5 hover:border-primary-200 hover:bg-surface hover:shadow-md max-lg:border-line max-lg:bg-surface max-lg:shadow-xs lg:in-[li:first-child]:border-primary-200 lg:in-[li:first-child]:bg-surface lg:in-[li:first-child]:shadow-xs"
            >
              <span className="flex items-start justify-between">
                <span aria-hidden className="flex size-10 items-center justify-center rounded-md bg-primary-100 text-primary-700">
                  <Icon className="size-5" />
                </span>
                <ArrowRight aria-hidden className="size-5 text-ink-muted transition-[transform,color] duration-(--duration-card) ease-out group-hover:translate-x-1 group-hover:text-primary-600" />
              </span>
              <span className="mt-3 font-semibold">{label}</span>
              <span className="text-13 text-ink-muted">{hint}</span>
            </Link>
          </li>
        ))}
      </Reveal>
    </nav>
  );
}
