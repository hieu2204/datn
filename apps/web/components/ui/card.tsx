import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/cn";

const cardVariants = cva("border", {
  variants: {
    /** `md` 12px cho thẻ danh sách, bảng, khối nội dung; `lg` 20px cho thẻ nổi (tóm tắt, thống kê, hero). */
    radius: { md: "rounded-md", lg: "rounded-lg", "2xl": "rounded-2xl" },
    padding: { none: "", sm: "p-4", md: "p-5 lg:p-6", lg: "p-6 lg:p-8" },
    tone: {
      surface: "border-line bg-surface shadow-xs",
      info: "border-primary-100 bg-primary-50",
      subtle: "border-transparent bg-subtle",
      inverse: "border-transparent bg-primary-900 text-on-dark",
    },
    interactive: {
      true: "transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-md",
      false: "",
    },
  },
  defaultVariants: { radius: "md", padding: "md", tone: "surface", interactive: false },
});

interface CardProps extends ComponentProps<"div">, VariantProps<typeof cardVariants> {
  asChild?: boolean;
}

export function Card({ radius, padding, tone, interactive, asChild = false, className, ...props }: CardProps) {
  const Component = asChild ? Slot.Root : "div";
  return <Component className={cn(cardVariants({ radius, padding, tone, interactive }), className)} {...props} />;
}

interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  /** Cấp thẻ tiêu đề, mặc định h2. */
  as?: "h2" | "h3" | "h4";
  id?: string;
  divided?: boolean;
  className?: string;
}

export function CardHeader({ title, description, action, as: Heading = "h2", id, divided = false, className }: CardHeaderProps) {
  return (
    <div className={cn("mb-4 flex items-start justify-between gap-4", divided && "border-b border-line pb-4", className)}>
      <div className="min-w-0">
        <Heading id={id} className="text-lg font-semibold text-ink">
          {title}
        </Heading>
        {description && <p className="mt-0.5 text-sm text-ink-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}
