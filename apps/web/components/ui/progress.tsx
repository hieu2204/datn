import { cn } from "@/lib/cn";

const tones = {
  primary: "bg-primary-600",
  teal: "bg-teal-600",
  accent: "bg-accent-600",
  danger: "bg-danger",
};

interface ProgressProps {
  value: number;
  max?: number;
  label: string;
  tone?: keyof typeof tones;
  size?: "sm" | "md";
  className?: string;
}

export function Progress({ value, max = 100, label, tone = "primary", size = "sm", className }: ProgressProps) {
  const percent = max > 0 ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={Math.min(value, max)}
      className={cn("w-full overflow-hidden rounded-full bg-muted", size === "sm" ? "h-1" : "h-2", className)}
    >
      <div className={cn("h-full rounded-full transition-[width] duration-500", tones[tone])} style={{ width: `${percent}%` }} />
    </div>
  );
}
