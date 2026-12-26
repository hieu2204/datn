import { Clock, Mail, MapPin, MessageCircle, Phone, TriangleAlert } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { ADDRESS, EMERGENCY_CALLS, EMERGENCY_TEXT, footerNav, HOTLINE, HOTLINE_HOURS, SUPPORT_EMAIL, telHref } from "@/lib/site";
import { Button } from "@/components/ui/button";
import { Logo } from "./logo";

const linkClasses = "touch-target rounded-sm text-sm text-on-dark-muted transition-colors hover:text-on-dark hover:underline underline-offset-4";
const factClasses = "flex items-start gap-2.5 text-sm text-on-dark-muted [&_svg]:mt-0.5 [&_svg]:size-4 [&_svg]:shrink-0";

export function Footer() {
  return (
    <footer className="relative isolate overflow-hidden text-on-dark">
      <Image src="/images/facility/building.webp" alt="" fill sizes="100vw" className="-z-20 object-cover" />
      <div aria-hidden className="absolute inset-0 -z-10 bg-footer-veil" />
      <div className="container-page pt-10 pb-8 md:pb-24 lg:pt-12">
        <section
          aria-label="Hỗ trợ đặt lịch"
          className="flex flex-col gap-5 rounded-2xl border border-on-dark/20 bg-on-dark/10 p-6 md:flex-row md:items-center md:justify-between lg:px-8"
        >
          <div>
            <h2 className="text-xl font-semibold">Cần hỗ trợ đặt lịch?</h2>
            <p className="mt-1 text-sm text-on-dark-muted">
              Gọi tổng đài {HOTLINE} ({HOTLINE_HOURS}) hoặc hỏi An Tâm AI bất cứ lúc nào.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 *:flex-1 md:*:flex-none">
            <Button asChild variant="on-dark-outline">
              <a href={telHref(HOTLINE)}>
                <Phone aria-hidden />
                Gọi {HOTLINE}
              </a>
            </Button>
            <Button asChild variant="on-dark">
              <Link href="/tro-ly">
                <MessageCircle aria-hidden />
                Hỏi An Tâm AI
              </Link>
            </Button>
          </div>
        </section>

        <div className="mt-8 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-[2.3fr_1fr_1fr_1.2fr]">
          <div className="flex flex-col gap-3 sm:col-span-2 lg:col-span-1">
            <Logo className="w-fit" />
            <p className="max-w-md text-sm text-on-dark-muted">Đặt lịch khám trực tuyến, quản lý lịch hẹn và hỏi trợ lý AI trong một nơi.</p>
            <p className={factClasses}>
              <MapPin aria-hidden />
              {ADDRESS}
            </p>
            <p className={factClasses}>
              <Phone aria-hidden />
              Hotline {HOTLINE} · Cấp cứu {EMERGENCY_TEXT}
            </p>
            <p className={factClasses}>
              <Mail aria-hidden />
              <a href={`mailto:${SUPPORT_EMAIL}`} className="touch-target rounded-sm hover:text-on-dark hover:underline">
                {SUPPORT_EMAIL}
              </a>
            </p>
            <p className="flex flex-wrap gap-2">
              {EMERGENCY_CALLS.map((number) => (
                <a
                  key={number}
                  href={telHref(number)}
                  className="touch-target inline-flex h-7 w-fit items-center gap-2 rounded-full bg-warning-bg px-3.5 text-xs font-semibold text-ink hover:brightness-95"
                >
                  <TriangleAlert aria-hidden className="size-3.5 text-warning" />
                  Cấp cứu 24/7 · gọi {number}
                </a>
              ))}
            </p>
          </div>
          {footerNav.map((group) => (
            <nav key={group.title} aria-label={group.title}>
              <h2 className="text-sm font-semibold">{group.title}</h2>
              <ul className="mt-4 flex flex-col gap-3">
                {group.links.map((link) => (
                  <li key={link.href}>
                    <Link href={link.href} className={linkClasses}>
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
          <div>
            <h2 className="text-sm font-semibold">Giờ làm việc</h2>
            <ul className="mt-4 flex flex-col gap-3">
              <li className={factClasses}>
                <Clock aria-hidden />
                Thứ Hai – Thứ Sáu: 7:00 – 17:00
              </li>
              <li className={factClasses}>
                <Clock aria-hidden />
                Thứ Bảy: 7:00 – 11:30
              </li>
              <li className={factClasses}>
                <TriangleAlert aria-hidden />
                Cấp cứu: 24/7
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 border-t border-on-dark/15 pt-6 text-13 text-on-dark-muted">
          <p className="max-w-5xl">
            Thông tin sức khỏe chỉ mang tính tham khảo, không thay thế tư vấn của bác sĩ. Ảnh minh họa do AI tạo; hồ sơ, đánh giá và lịch hẹn là dữ liệu mô phỏng.
          </p>
          <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-between">
            <p>© 2026 Bệnh viện An Tâm · Đồ án tốt nghiệp, dữ liệu minh họa</p>
            <p className="flex gap-3">
              <Link href="/dieu-khoan" className="touch-target rounded-sm hover:text-on-dark hover:underline">
                Điều khoản sử dụng
              </Link>
              <span aria-hidden>·</span>
              <Link href="/bao-mat" className="touch-target rounded-sm hover:text-on-dark hover:underline">
                Chính sách bảo mật
              </Link>
            </p>
          </div>
        </div>
      </div>
    </footer>
  );
}
