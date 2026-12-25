"use client";

import { ChevronDown } from "lucide-react";
import { Accordion as Primitive } from "radix-ui";
import type { ReactNode } from "react";

interface AccordionProps {
  items: readonly { id: string; title: ReactNode; content: ReactNode }[];
  defaultOpen?: string;
}

/** Danh sách câu hỏi mở/đóng, mở một mục một lúc. */
export function Accordion({ items, defaultOpen }: AccordionProps) {
  return (
    <Primitive.Root type="single" collapsible defaultValue={defaultOpen} className="divide-y divide-line">
      {items.map((item) => (
        <Primitive.Item key={item.id} value={item.id}>
          <Primitive.Header>
            <Primitive.Trigger className="group flex min-h-12 w-full items-center justify-between gap-4 rounded-8 py-3.5 text-left text-base font-semibold text-ink transition-colors hover:text-primary-700">
              {item.title}
              <ChevronDown aria-hidden className="size-5 shrink-0 text-ink-muted transition-transform group-data-[state=open]:rotate-180" />
            </Primitive.Trigger>
          </Primitive.Header>
          <Primitive.Content className="pb-4 text-sm text-ink-muted data-[state=open]:animate-fade-in">{item.content}</Primitive.Content>
        </Primitive.Item>
      ))}
    </Primitive.Root>
  );
}
