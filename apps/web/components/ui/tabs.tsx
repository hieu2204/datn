"use client";

import Link from "next/link";
import { Tabs as Primitive } from "radix-ui";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export interface TabItem<T extends string = string> {
  value: T;
  label: ReactNode;
  /** Số trong ngoặc sau nhãn: "Sắp tới (2)". */
  count?: number;
  icon?: ReactNode;
  content?: ReactNode;
}

type Appearance = "underline" | "pill";

const listClasses: Record<Appearance, string> = {
  underline: "relative flex gap-6 overflow-x-auto border-b border-line scrollbar-none",
  pill: "relative -mx-1 flex gap-2 overflow-x-auto px-1 py-1 scrollbar-none",
};

const itemBase = "inline-flex shrink-0 items-center gap-2 text-sm font-medium whitespace-nowrap transition-colors [&_svg]:size-4.5";
// Trạng thái chọn viết hai lần vì Tabs dùng data-state, còn TabLinks dùng aria-current.
const itemClasses: Record<Appearance, string> = {
  underline: cn(
    itemBase,
    "-mb-px min-h-12 border-b-2 border-transparent text-ink-muted hover:text-ink focus-visible:-outline-offset-2",
    "data-[state=active]:border-primary-600 data-[state=active]:text-primary-700",
    "aria-[current=page]:border-primary-600 aria-[current=page]:text-primary-700",
  ),
  pill: cn(
    itemBase,
    "min-h-11 rounded-full border border-line bg-surface px-4 text-ink-muted hover:border-primary-600 hover:text-primary-700 lg:min-h-9.5",
    "data-[state=active]:border-primary-600 data-[state=active]:bg-primary-600 data-[state=active]:text-on-primary",
    "aria-[current=page]:border-primary-600 aria-[current=page]:bg-primary-600 aria-[current=page]:text-on-primary",
  ),
};

function ItemContent({ icon, label, count }: Pick<TabItem, "icon" | "label" | "count">) {
  return (
    <>
      {icon}
      <span>
        {label}
        {count !== undefined && ` (${count})`}
      </span>
    </>
  );
}

interface TabsProps<T extends string> {
  items: readonly TabItem<T>[];
  value: T;
  onValueChange: (value: T) => void;
  "aria-label": string;
  appearance?: Appearance;
  className?: string;
  /** Nội dung dùng chung cho mọi tab, thay cho `content` của từng mục. */
  children?: ReactNode;
}

export function Tabs<T extends string>({ items, value, onValueChange, appearance = "underline", className, children, ...aria }: TabsProps<T>) {
  return (
    <Primitive.Root value={value} onValueChange={(next) => onValueChange(next as T)} className={className}>
      <Primitive.List {...aria} className={listClasses[appearance]}>
        {items.map((item) => (
          <Primitive.Trigger key={item.value} value={item.value} className={itemClasses[appearance]}>
            <ItemContent {...item} />
          </Primitive.Trigger>
        ))}
      </Primitive.List>
      {items.map((item) => (
        <Primitive.Content key={item.value} value={item.value} className="pt-5">
          {children ?? item.content}
        </Primitive.Content>
      ))}
    </Primitive.Root>
  );
}

interface TabLinksProps {
  items: readonly (Pick<TabItem, "label" | "count" | "icon"> & { href: string })[];
  /** `href` của mục đang mở. */
  current: string;
  "aria-label": string;
  appearance?: Appearance;
  className?: string;
}

/** Tab là liên kết thật, dùng khi trạng thái nằm trên URL. */
export function TabLinks({ items, current, appearance = "underline", className, ...aria }: TabLinksProps) {
  return (
    <nav {...aria} className={cn(listClasses[appearance], className)}>
      {items.map((item) => (
        <Link key={item.href} href={item.href} aria-current={item.href === current ? "page" : undefined} className={itemClasses[appearance]}>
          <ItemContent {...item} />
        </Link>
      ))}
    </nav>
  );
}
