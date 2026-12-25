"use client";

import { Tooltip as Primitive } from "radix-ui";
import type { ReactNode } from "react";

export const TooltipProvider = Primitive.Provider;

interface TooltipProps {
  content: ReactNode;
  /** Một phần tử nhận được focus (nút, liên kết). */
  children: ReactNode;
  side?: "top" | "right" | "bottom" | "left";
}

/** Chỉ để bổ sung: thông tin bắt buộc phải hiện sẵn vì màn chạm không có hover. */
export function Tooltip({ content, children, side = "top" }: TooltipProps) {
  return (
    <Primitive.Root>
      <Primitive.Trigger asChild>{children}</Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content
          side={side}
          sideOffset={6}
          collisionPadding={8}
          className="z-70 max-w-64 rounded-8 bg-inverse px-3 py-1.5 text-13 text-on-dark shadow-md data-[state=delayed-open]:animate-fade-in"
        >
          {content}
          <Primitive.Arrow className="fill-inverse" />
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
