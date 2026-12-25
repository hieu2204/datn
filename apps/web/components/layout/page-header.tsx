import type { LucideIcon } from "lucide-react";
import Image from "next/image";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Breadcrumb } from "@/components/ui/breadcrumb";

interface PageHeaderProps {
  title: ReactNode;
  icon?: LucideIcon;
  description?: ReactNode;
  /** Nút hoặc liên kết bên phải tiêu đề. */
  actions?: ReactNode;
  /** `teal` cho khung nhân viên. */
  tone?: "primary" | "teal";
  size?: "md" | "lg";
  className?: string;
}

/** Tiêu đề trang có ô icon, dùng trong khung tài khoản, đặt lịch và nhân viên. */
export function PageHeader({ title, icon: Icon, description, actions, tone = "primary", size = "md", className }: PageHeaderProps) {
  return (
    <div className={cn("flex flex-wrap items-center justify-between gap-4", className)}>
      <div className="min-w-0">
        <div className="flex items-center gap-3">
          {Icon && (
            <span
              aria-hidden
              className={cn("flex size-9 shrink-0 items-center justify-center rounded-8", tone === "teal" ? "bg-teal-100 text-teal-700" : "bg-primary-50 text-primary-600")}
            >
              <Icon className="size-5" />
            </span>
          )}
          <h1 className={cn("font-bold", size === "lg" ? "text-2xl md:text-3xl" : "text-2xl")}>{title}</h1>
        </div>
        {description && <p className="mt-1 text-sm text-ink-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

interface PageHeroProps {
  title: ReactNode;
  icon?: LucideIcon;
  description?: ReactNode;
  breadcrumb: readonly { label: string; href?: string }[];
  /** Ảnh bên phải từ 1024px, ví dụ "/images/hero/consult.webp". */
  image?: string;
  /** Ô tìm kiếm hoặc nút dưới mô tả. */
  children?: ReactNode;
}

/** Dải đầu trang nền xanh nhạt, góc dưới phải bo lớn, ảnh mờ dần vào nền. */
export function PageHero({ title, icon: Icon, description, breadcrumb, image, children }: PageHeroProps) {
  return (
    <section className="relative isolate overflow-hidden bg-primary-50 lg:rounded-br-[4.5rem]">
      {image && (
        <div aria-hidden className="absolute inset-y-0 right-0 -z-10 hidden w-[34%] lg:block">
          <Image src={image} alt="" fill sizes="34vw" preload className="object-cover object-[70%_25%]" />
          <div className="absolute inset-0 bg-linear-to-r from-primary-50 from-15% to-transparent to-65%" />
        </div>
      )}
      <div className="container-page py-8 lg:py-10">
        <Breadcrumb items={breadcrumb} />
        <div className="mt-4 max-w-2xl">
          <h1 className="flex items-center gap-3 text-3xl font-bold">
            {Icon && <Icon aria-hidden className="size-7 shrink-0 text-primary-600" />}
            {title}
          </h1>
          {description && <p className="mt-2 text-ink-muted">{description}</p>}
          {children && <div className="mt-5">{children}</div>}
        </div>
      </div>
    </section>
  );
}
