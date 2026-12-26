import { ArrowLeft, Check, Stethoscope, User } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "./logo";
import { MAIN_ID, SkipLink } from "./skip-link";
import { ThemeToggle } from "./theme-toggle";

const intros = {
  patient: {
    icon: User,
    headline: "Đặt lịch khám, xem lịch hẹn và hỏi trợ lý AI ở một nơi",
    points: ["Xem giờ trống theo thời gian thực", "Đặt lịch cho cả gia đình với tối đa 5 hồ sơ", "Email xác nhận và nhắc lịch tự động"],
  },
  staff: {
    icon: Stethoscope,
    headline: "Trang làm việc của nhân viên bệnh viện",
    points: ["Lễ tân: tiếp nhận, check-in và đặt lịch hộ", "Bác sĩ: lịch khám hôm nay và lịch tuần", "Quản trị: bác sĩ, đánh giá, kho tri thức và cài đặt"],
  },
};

interface AuthShellProps {
  title: string;
  description?: ReactNode;
  children: ReactNode;
  /** Dòng số liệu trong khung trắng bên trái, lấy từ GET /hospital. */
  highlight?: ReactNode;
  audience?: keyof typeof intros;
  /** Tắt khi người dùng đã đăng nhập khu nhân viên: trang công khai không dành cho họ. */
  homeLink?: boolean;
}

/** Khung đăng nhập, đăng ký, OTP, quên mật khẩu: ảnh bên trái từ 1024px, thẻ biểu mẫu bên phải. */
export function AuthShell({ title, description, children, highlight, audience = "patient", homeLink = true }: AuthShellProps) {
  const { icon: Icon, headline, points } = intros[audience];
  return (
    <div className="grid min-h-dvh lg:grid-cols-[39%_1fr]">
      <SkipLink />
      <aside className="relative isolate hidden flex-col justify-between overflow-hidden rounded-br-[7rem] p-14 text-on-dark lg:flex">
        <Image src="/images/facility/lobby.webp" alt="" fill sizes="39vw" preload className="-z-20 object-cover" />
        <div aria-hidden className="absolute inset-0 -z-10 bg-primary-900/85" />
        <Logo href={homeLink ? "/" : "/nhan-vien/dang-nhap"} className="w-fit" />
        <div>
          <div className="flex items-start gap-3.5">
            <span aria-hidden className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-8 bg-primary-50 text-primary-600">
              <Icon className="size-5" />
            </span>
            <p className="text-2xl font-semibold">{headline}</p>
          </div>
          <ul className="mt-6 flex flex-col gap-4">
            {points.map((point) => (
              <li key={point} className="flex items-center gap-3">
                <Check aria-hidden className="size-5 shrink-0" />
                {point}
              </li>
            ))}
          </ul>
          {highlight && <p className="mt-6 rounded-16 bg-surface p-5 text-sm text-ink">{highlight}</p>}
        </div>
        <p className="text-13 text-on-dark-muted">© 2026 Bệnh viện An Tâm · Đồ án tốt nghiệp, dữ liệu minh họa · Ảnh minh họa do AI tạo</p>
      </aside>
      <div className="flex min-w-0 flex-col px-4 py-6 sm:px-10">
        <header className="flex items-center justify-between gap-4">
          {homeLink ? (
            <Link href="/" className="touch-target inline-flex items-center gap-2 rounded-sm text-sm font-medium text-ink-muted hover:text-primary-700">
              <ArrowLeft aria-hidden className="size-4" />
              Về trang chủ
            </Link>
          ) : (
            <span />
          )}
          <ThemeToggle />
        </header>
        <main id={MAIN_ID} tabIndex={-1} className="flex flex-1 items-center justify-center py-8 outline-none">
          <div className="w-full max-w-[31.25rem] rounded-16 border border-line bg-surface p-5 shadow-sm sm:p-10">
            <h1 className="text-3xl font-bold">{title}</h1>
            {description && <p className="mt-2 text-sm text-ink-muted">{description}</p>}
            <div className="mt-6">{children}</div>
          </div>
        </main>
        <footer className="text-center text-xs text-ink-muted lg:hidden">Đồ án tốt nghiệp, dữ liệu minh họa</footer>
      </div>
    </div>
  );
}
