import { CloudOff, Inbox, RefreshCw, SearchX, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { isApiError } from "@/lib/api/error";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/lib/errors";
import { Button } from "./button";

interface StateProps {
  icon: LucideIcon;
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  tone?: "primary" | "danger";
  className?: string;
}

function State({ icon: Icon, title, description, action, tone = "primary", className }: StateProps) {
  return (
    <div className={cn("flex flex-col items-center px-6 py-12 text-center", className)}>
      <span
        aria-hidden
        className={cn("flex size-16 items-center justify-center rounded-lg", tone === "danger" ? "bg-danger-bg text-danger" : "bg-primary-50 text-primary-600")}
      >
        <Icon className="size-7" strokeWidth={1.75} />
      </span>
      <p className="mt-5 text-lg font-semibold text-ink">{title}</p>
      {description && <p className="mt-1.5 max-w-md text-sm text-ink-muted">{description}</p>}
      {action && <div className="mt-6 flex flex-wrap justify-center gap-3">{action}</div>}
    </div>
  );
}

export function EmptyState({ icon = Inbox, ...props }: Omit<StateProps, "icon" | "tone"> & { icon?: LucideIcon }) {
  return <State icon={icon} {...props} />;
}

interface ErrorStateProps {
  error?: unknown;
  title?: ReactNode;
  description?: ReactNode;
  onRetry?: () => void;
  retrying?: boolean;
  action?: ReactNode;
  className?: string;
}

/** Lỗi tải dữ liệu, có nút Thử lại. 404 thì không mời thử lại vì kết quả sẽ như cũ. */
export function ErrorState({ error, title, description, onRetry, retrying = false, action, className }: ErrorStateProps) {
  const notFound = isApiError(error, "NOT_FOUND");
  return (
    <div role="alert">
      <State
        icon={notFound ? SearchX : CloudOff}
        tone={notFound ? "primary" : "danger"}
        title={title ?? (notFound ? "Không tìm thấy" : "Chưa tải được dữ liệu")}
        description={description ?? errorMessage(error)}
        className={className}
        action={
          (action || (onRetry && !notFound)) && (
            <>
              {onRetry && !notFound && (
                <Button variant="secondary" loading={retrying} onClick={onRetry}>
                  {!retrying && <RefreshCw aria-hidden />}
                  Thử lại
                </Button>
              )}
              {action}
            </>
          )
        }
      />
    </div>
  );
}
