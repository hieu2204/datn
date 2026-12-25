import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Progress } from "@/components/ui/progress";

interface StatCardProps {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  /** Thẻ nền xanh đậm, dùng cho con số chính đứng đầu hàng. */
  emphasis?: boolean;
  progress?: { value: number; max?: number; tone?: "primary" | "teal" | "accent" | "danger" };
  className?: string;
}

export function StatCard({ label, value, hint, emphasis = false, progress, className }: StatCardProps) {
  return (
    <div className={cn("flex flex-col rounded-16 border p-5 shadow-xs", emphasis ? "border-transparent bg-primary-900 text-on-dark" : "border-line bg-surface", className)}>
      <p className={cn("text-sm", emphasis ? "text-on-dark-muted" : "text-ink-muted")}>{label}</p>
      <p className="mt-0.5 text-3xl font-semibold tabular-nums">{value}</p>
      {hint && <p className={cn("text-13", emphasis ? "text-on-dark-muted" : "text-ink-muted")}>{hint}</p>}
      {progress && <Progress {...progress} label={label} className="mt-3" />}
    </div>
  );
}
