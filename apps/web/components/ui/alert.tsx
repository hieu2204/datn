import { CircleAlert, CircleCheck, Info, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export type AlertTone = "info" | "success" | "warning" | "danger" | "neutral";

const tones: Record<AlertTone, { icon: LucideIcon; box: string; accent: string }> = {
  info: { icon: Info, box: "bg-info-bg", accent: "text-info" },
  success: { icon: CircleCheck, box: "bg-success-bg", accent: "text-success" },
  warning: { icon: TriangleAlert, box: "bg-warning-bg", accent: "text-warning" },
  danger: { icon: CircleAlert, box: "bg-danger-bg", accent: "text-danger" },
  neutral: { icon: Info, box: "bg-muted", accent: "text-ink-muted" },
};

interface AlertProps {
  tone?: AlertTone;
  title?: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  icon?: LucideIcon;
  className?: string;
  "data-testid"?: string;
}

/** `danger` được đọc ngay (role=alert), các loại khác đọc khi rảnh (role=status). */
export function Alert({ tone = "info", title, children, action, icon, className, ...rest }: AlertProps) {
  const { icon: DefaultIcon, box, accent } = tones[tone];
  const Icon = icon ?? DefaultIcon;
  return (
    <div {...rest} role={tone === "danger" ? "alert" : "status"} className={cn("flex items-start gap-3 rounded-md p-4 text-sm text-ink", box, className)}>
      <Icon aria-hidden className={cn("size-5 shrink-0", accent)} />
      <div className="min-w-0 flex-1">
        {title && <p className={cn("font-semibold", accent)}>{title}</p>}
        {children && <div className={cn(title && "mt-0.5")}>{children}</div>}
        {action && <div className="mt-3 flex flex-wrap gap-2">{action}</div>}
      </div>
    </div>
  );
}
