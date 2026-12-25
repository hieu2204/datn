"use client";

import { DropdownMenu as Primitive } from "radix-ui";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export interface MenuItem {
  label: string;
  icon?: ReactNode;
  /** Có `href` thì là liên kết, không thì gọi `onSelect`. */
  href?: string;
  onSelect?: () => void;
  tone?: "default" | "danger";
  disabled?: boolean;
  /** Kẻ vạch ngăn phía trên mục này. */
  separated?: boolean;
}

interface DropdownMenuProps {
  trigger: ReactNode;
  items: readonly MenuItem[];
  header?: ReactNode;
  align?: "start" | "end";
}

export function DropdownMenu({ trigger, items, header, align = "end" }: DropdownMenuProps) {
  return (
    <Primitive.Root modal={false}>
      <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content
          align={align}
          sideOffset={8}
          collisionPadding={12}
          className="z-60 min-w-60 rounded-md border border-line bg-surface p-1.5 shadow-lg data-[state=open]:animate-pop-in"
        >
          {header && <div className="border-b border-line px-3 pt-1.5 pb-3">{header}</div>}
          {items.map((item) => {
            const classes = cn(
              "flex min-h-11 w-full cursor-pointer items-center gap-3 rounded-8 px-3 text-sm font-medium outline-none data-disabled:pointer-events-none data-disabled:opacity-50 lg:min-h-10 [&_svg]:size-4.5",
              item.tone === "danger" ? "text-danger data-highlighted:bg-danger-bg" : "text-ink data-highlighted:bg-primary-50 data-highlighted:text-primary-700",
            );
            return (
              <div key={item.label}>
                {item.separated && <Primitive.Separator className="my-1.5 h-px bg-line" />}
                <Primitive.Item asChild={Boolean(item.href)} disabled={item.disabled} onSelect={item.onSelect} className={classes}>
                  {item.href ? (
                    <Link href={item.href}>
                      {item.icon}
                      {item.label}
                    </Link>
                  ) : (
                    <>
                      {item.icon}
                      {item.label}
                    </>
                  )}
                </Primitive.Item>
              </div>
            );
          })}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
