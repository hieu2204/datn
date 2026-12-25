import { Check } from "lucide-react";
import { Fragment } from "react";
import { cn } from "@/lib/cn";

interface StepperProps {
  steps: readonly string[];
  /** Bước hiện tại, đếm từ 1. */
  current: number;
  /** Có thì các bước đã xong bấm quay lại được. */
  onStepClick?: (step: number) => void;
  className?: string;
}

/** Desktop: vòng tròn số. Dưới 768px: "Bước 2/4 · Ngày giờ" và thanh tiến độ. */
export function Stepper({ steps, current, onStepClick, className }: StepperProps) {
  const next = steps[current];
  return (
    <div className={className}>
      <ol aria-label="Các bước đặt lịch" className="hidden items-center gap-4 md:flex">
        {steps.map((label, index) => {
          const step = index + 1;
          const done = step < current;
          const active = step === current;
          const content = (
            <>
              <span
                aria-hidden
                className={cn(
                  "flex size-7 shrink-0 items-center justify-center rounded-full text-sm font-semibold",
                  done && "bg-primary-100 text-primary-700",
                  active && "bg-primary-600 text-on-primary",
                  !done && !active && "bg-muted text-ink-muted",
                )}
              >
                {done ? <Check className="size-4" strokeWidth={2.5} /> : step}
              </span>
              <span className={cn("text-sm whitespace-nowrap", done || active ? "font-medium text-ink" : "text-ink-muted")}>{label}</span>
              {done && <span className="sr-only">, đã xong</span>}
            </>
          );
          return (
            <Fragment key={label}>
              <li aria-current={active ? "step" : undefined}>
                {done && onStepClick ? (
                  <button type="button" onClick={() => onStepClick(step)} className="flex items-center gap-2.5 rounded-8 hover:[&>span]:text-primary-700">
                    {content}
                  </button>
                ) : (
                  <span className="flex items-center gap-2.5">{content}</span>
                )}
              </li>
              {step < steps.length && <li aria-hidden className={cn("h-0.5 w-14 rounded-full", done ? "bg-primary-200" : "bg-line")} />}
            </Fragment>
          );
        })}
      </ol>
      <div className="md:hidden">
        <div className="flex items-baseline justify-between gap-3 text-sm">
          <p aria-live="polite" className="font-medium text-primary-700">
            Bước {current}/{steps.length} · {steps[current - 1]}
          </p>
          {next && <p className="truncate text-13 text-ink-muted">Tiếp: {next}</p>}
        </div>
        <div aria-hidden className="mt-2 flex gap-1">
          {steps.map((label, index) => (
            <span key={label} className={cn("h-1 flex-1 rounded-full", index < current ? "bg-primary-600" : "bg-line")} />
          ))}
        </div>
      </div>
    </div>
  );
}
