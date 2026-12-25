import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/cn";

const badgeVariants = cva("inline-flex w-fit items-center gap-1 rounded-full px-2.5 font-medium whitespace-nowrap [&_svg]:size-3.5 [&_svg]:shrink-0", {
  variants: {
    tone: {
      neutral: "bg-muted text-ink-muted",
      primary: "bg-primary-50 text-primary-700",
      teal: "bg-teal-50 text-teal-700",
      accent: "bg-accent-50 text-accent-700",
      success: "bg-success-bg text-success",
      warning: "bg-warning-bg text-warning",
      danger: "bg-danger-bg text-danger",
      outline: "border border-line bg-surface text-ink-muted",
      solid: "bg-danger text-on-primary",
    },
    size: { sm: "h-5 text-xs", md: "h-6.5 text-13" },
  },
  defaultVariants: { tone: "neutral", size: "md" },
});

export type BadgeTone = NonNullable<VariantProps<typeof badgeVariants>["tone"]>;

export function Badge({ tone, size, className, ...props }: ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ tone, size }), className)} {...props} />;
}

/** Số đếm tròn trên menu; ẩn khi bằng 0. */
export function CountBadge({ count, label, tone = "neutral" }: { count: number; label: string; tone?: "neutral" | "danger" }) {
  if (count <= 0) return null;
  return (
    <span
      className={cn(
        "inline-flex h-5.5 min-w-5.5 items-center justify-center rounded-full px-1.5 text-xs font-medium tabular-nums",
        tone === "danger" ? "bg-danger text-on-primary" : "bg-muted text-ink-muted",
      )}
    >
      <span aria-hidden>{count > 99 ? "99+" : count}</span>
      <span className="sr-only">{`${count} ${label}`}</span>
    </span>
  );
}
