import { cva, type VariantProps } from "class-variance-authority";
import { LoaderCircle } from "lucide-react";
import { Slot } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/cn";

export const buttonVariants = cva(
  [
    "inline-flex shrink-0 items-center justify-center gap-2 rounded-md font-semibold whitespace-nowrap select-none",
    "transition-[background-color,border-color,color,box-shadow,transform] duration-150 active:translate-y-px",
    "disabled:pointer-events-none disabled:opacity-50 aria-disabled:pointer-events-none aria-disabled:opacity-50",
    "[&_svg]:shrink-0",
  ],
  {
    variants: {
      variant: {
        primary: "bg-primary-600 text-on-primary shadow-xs hover:bg-primary-700 hover:shadow-sm",
        secondary: "border border-line-strong bg-surface text-ink hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700",
        ghost: "text-ink hover:bg-muted",
        danger: "bg-danger text-on-primary shadow-xs hover:brightness-90",
        accent: "bg-accent-600 text-on-primary shadow-xs hover:bg-accent-700",
        /* Biến thể theo ngữ cảnh của năm kiểu trên. */
        "danger-outline": "border border-danger bg-surface text-danger hover:bg-danger-bg",
        soft: "bg-primary-50 text-primary-700 hover:bg-primary-100",
        "on-dark": "bg-on-dark text-primary-700 shadow-sm hover:bg-on-dark/90 dark:text-primary-100",
        "on-dark-outline": "border border-on-dark/50 text-on-dark hover:border-on-dark hover:bg-on-dark/10",
        link: "rounded-sm text-primary-700 underline-offset-4 hover:underline",
      },
      size: {
        sm: "h-9 px-3.5 text-sm [&_svg]:size-4",
        md: "h-11 px-4 text-sm lg:h-10 [&_svg]:size-4",
        lg: "h-12 px-6 text-base [&_svg]:size-5",
        icon: "size-11 lg:size-10 [&_svg]:size-5",
        "icon-sm": "touch-target size-9 [&_svg]:size-4",
      },
      fullWidth: { true: "w-full", false: "" },
    },
    compoundVariants: [{ variant: "link", className: "h-auto px-0" }],
    defaultVariants: { variant: "primary", size: "md", fullWidth: false },
  },
);

export interface ButtonProps extends ComponentProps<"button">, VariantProps<typeof buttonVariants> {
  /** Hiện vòng quay và khóa nút, chữ giữ nguyên để không giật bố cục. */
  loading?: boolean;
  /** Vẽ kiểu nút lên phần tử con, thường là <Link>. */
  asChild?: boolean;
}

export function Button({ variant, size, fullWidth, loading = false, asChild = false, className, disabled, children, type, ...props }: ButtonProps) {
  const classes = cn(buttonVariants({ variant, size, fullWidth }), className);
  if (asChild) {
    return (
      <Slot.Root className={classes} {...props}>
        {children}
      </Slot.Root>
    );
  }
  return (
    <button type={type ?? "button"} className={classes} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {loading && <LoaderCircle aria-hidden className="animate-spin" />}
      {children}
    </button>
  );
}
