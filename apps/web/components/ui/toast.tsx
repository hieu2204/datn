"use client";

import { CircleAlert, CircleCheck, Info, LoaderCircle, TriangleAlert } from "lucide-react";
import { Toaster as Sonner, toast } from "sonner";
import { errorMessage } from "@/lib/errors";

export { toast };

/** Báo lỗi từ API bằng câu chữ chung ở lib/errors.ts. */
export function toastError(error: unknown) {
  toast.error(errorMessage(error));
}

export function Toaster() {
  return (
    <Sonner
      // Nằm dưới đáy để không che tiêu đề và ô tìm; điện thoại chừa chỗ cho thanh nút ghim ở đáy.
      position="bottom-center"
      offset={24}
      mobileOffset={{ bottom: 120 }}
      containerAriaLabel="Thông báo"
      icons={{
        success: <CircleCheck className="size-5 text-success" />,
        error: <CircleAlert className="size-5 text-danger" />,
        warning: <TriangleAlert className="size-5 text-warning" />,
        info: <Info className="size-5 text-info" />,
        loading: <LoaderCircle className="size-5 animate-spin text-primary-600" />,
      }}
      toastOptions={{
        unstyled: true,
        classNames: {
          toast:
            "pointer-events-auto flex w-full items-start gap-3 rounded-md border border-line bg-surface p-4 font-sans text-sm text-ink shadow-lg sm:w-96",
          title: "font-medium",
          description: "mt-0.5 text-13 text-ink-muted",
          actionButton: "ml-auto shrink-0 font-semibold text-primary-700 hover:underline",
        },
      }}
    />
  );
}
