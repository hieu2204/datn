"use client";

import { X } from "lucide-react";
import { Dialog as Primitive } from "radix-ui";
import { useState, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/lib/errors";
import { Alert } from "./alert";
import { Button } from "./button";

const overlayClasses = "fixed inset-0 z-50 bg-inverse/55 data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in";

function CloseButton({ className }: { className?: string }) {
  return (
    <Primitive.Close asChild>
      <Button variant="ghost" size="icon-sm" aria-label="Đóng" className={cn("text-ink-muted", className)}>
        <X aria-hidden />
      </Button>
    </Primitive.Close>
  );
}

interface DialogProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  /** Nút mở; bỏ trống khi điều khiển bằng `open`. */
  trigger?: ReactNode;
  title: ReactNode;
  description?: ReactNode;
  children?: ReactNode;
  /** Hàng nút cuối. Mobile xếp dọc, nút chính nằm trên. */
  footer?: ReactNode;
  size?: "sm" | "md" | "lg";
  /** false: không đóng bằng Esc, bấm nền hay nút X (đang gửi dữ liệu). */
  dismissible?: boolean;
  "data-testid"?: string;
}

const widths = { sm: "sm:max-w-md", md: "sm:max-w-xl", lg: "sm:max-w-3xl" };

/** Hộp thoại giữa màn hình; dưới 640px thành tấm trượt từ đáy lên. */
export function Dialog({ open, onOpenChange, trigger, title, description, children, footer, size = "sm", dismissible = true, ...rest }: DialogProps) {
  const block = (event: Event) => {
    if (!dismissible) event.preventDefault();
  };
  return (
    <Primitive.Root open={open} onOpenChange={onOpenChange}>
      {trigger && <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>}
      <Primitive.Portal>
        <Primitive.Overlay className={overlayClasses} />
        <Primitive.Content
          {...rest}
          {...(!description && { "aria-describedby": undefined })}
          onEscapeKeyDown={block}
          onInteractOutside={block}
          className={cn(
            "fixed inset-x-0 bottom-0 z-50 flex max-h-[90dvh] flex-col rounded-t-2xl bg-surface shadow-lg outline-none",
            "data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in",
            "sm:inset-x-4 sm:top-1/2 sm:bottom-auto sm:mx-auto sm:max-h-[85dvh] sm:-translate-y-1/2 sm:rounded-lg",
            "sm:data-[state=closed]:animate-fade-out sm:data-[state=open]:animate-pop-in",
            widths[size],
          )}
        >
          <span aria-hidden className="mx-auto mt-2.5 h-1 w-10 shrink-0 rounded-full bg-line sm:hidden" />
          <div className="flex items-start justify-between gap-4 px-5 pt-4 pb-3 sm:px-6 sm:pt-6">
            <div className="min-w-0">
              <Primitive.Title className="text-xl font-semibold text-ink">{title}</Primitive.Title>
              {description && <Primitive.Description className="mt-1 text-sm text-ink-muted">{description}</Primitive.Description>}
            </div>
            {dismissible && <CloseButton className="-mt-1 -mr-2" />}
          </div>
          {children && <div className="min-h-0 flex-1 overflow-y-auto px-5 pt-1 pb-5 sm:px-6">{children}</div>}
          {footer && (
            <div className="flex flex-col-reverse gap-2.5 border-t border-line px-5 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))] *:w-full sm:flex-row sm:justify-end sm:px-6 sm:*:w-auto">
              {footer}
            </div>
          )}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}

/** Nút bất kỳ trong Dialog/Drawer bấm vào thì đóng. */
export const DialogClose = Primitive.Close;

interface ConfirmDialogProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  trigger?: ReactNode;
  title: ReactNode;
  description?: ReactNode;
  children?: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  tone?: "primary" | "danger";
  /** Khóa nút xác nhận khi còn thiếu thông tin trong hộp. */
  confirmDisabled?: boolean;
  /** Trả về Promise thì nút quay tới khi xong; thành công tự đóng, lỗi hiện ngay trong hộp. */
  onConfirm: () => unknown;
}

export function ConfirmDialog({ open, onOpenChange, trigger, confirmLabel, cancelLabel = "Quay lại", tone = "primary", confirmDisabled = false, onConfirm, children, ...text }: ConfirmDialogProps) {
  const [innerOpen, setInnerOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const change = (next: boolean) => {
    if (pending) return;
    setError(null);
    setInnerOpen(next);
    onOpenChange?.(next);
  };

  async function confirm() {
    setPending(true);
    setError(null);
    try {
      await onConfirm();
      setInnerOpen(false);
      onOpenChange?.(false);
    } catch (cause) {
      setError(cause);
    } finally {
      setPending(false);
    }
  }

  return (
    <Dialog
      {...text}
      open={open ?? innerOpen}
      onOpenChange={change}
      trigger={trigger}
      dismissible={!pending}
      footer={
        <>
          <Button variant="secondary" disabled={pending} onClick={() => change(false)}>
            {cancelLabel}
          </Button>
          <Button variant={tone} loading={pending} disabled={confirmDisabled} onClick={confirm}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      {(children || error !== null) && (
        <div className="flex flex-col gap-4">
          {children}
          {error !== null && <Alert tone="danger">{errorMessage(error)}</Alert>}
        </div>
      )}
    </Dialog>
  );
}

interface DrawerProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  trigger?: ReactNode;
  title: string;
  /** Ẩn thanh tiêu đề, tên vẫn được đọc cho trình đọc màn hình. */
  hideHeader?: boolean;
  side?: "left" | "right";
  children: ReactNode;
  className?: string;
}

/** Ngăn kéo cạnh màn hình: menu mobile, bộ lọc, chi tiết. */
export function Drawer({ open, onOpenChange, trigger, title, hideHeader = false, side = "right", children, className }: DrawerProps) {
  return (
    <Primitive.Root open={open} onOpenChange={onOpenChange}>
      {trigger && <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>}
      <Primitive.Portal>
        <Primitive.Overlay className={overlayClasses} />
        <Primitive.Content
          aria-describedby={undefined}
          className={cn(
            "fixed inset-y-0 z-50 flex w-[min(22rem,88vw)] flex-col bg-surface shadow-lg outline-none data-[state=closed]:animate-fade-out",
            side === "left" ? "left-0 data-[state=open]:animate-slide-left-in" : "right-0 data-[state=open]:animate-slide-right-in",
            className,
          )}
        >
          <div className={cn("flex h-16 shrink-0 items-center justify-between border-b border-line px-5", hideHeader && "sr-only")}>
            <Primitive.Title className="text-lg font-semibold">{title}</Primitive.Title>
            <CloseButton className="-mr-2" />
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
