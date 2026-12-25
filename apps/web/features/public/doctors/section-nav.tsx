"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";

/** Mục lục ngang dính dưới đầu trang, sáng theo phần đang đọc. */
export function SectionNav({ items }: { items: readonly { id: string; label: string }[] }) {
  const [current, setCurrent] = useState(items[0]?.id);
  useEffect(() => {
    const observer = new IntersectionObserver(
      // Tính lại từ vị trí thật: cuộn nhanh có thể nhảy qua một phần mà không báo giao nhau.
      () => {
        // Màn hình rất cao thì vạch đọc vẫn nằm gần đầu trang.
        const line = Math.min(window.innerHeight * 0.3, 360);
        const passed = items.filter(({ id }) => (document.getElementById(id)?.getBoundingClientRect().top ?? Infinity) <= line);
        setCurrent((passed.at(-1) ?? items[0])?.id);
      },
      // Vùng nhận là dải ngang ngay dưới đầu trang.
      { rootMargin: "-20% 0px -70% 0px" },
    );
    for (const { id } of items) {
      const target = document.getElementById(id);
      if (target) observer.observe(target);
    }
    return () => observer.disconnect();
  }, [items]);

  return (
    <nav aria-label="Các phần của hồ sơ" className="sticky top-16 z-20 border-b border-line bg-surface shadow-xs lg:top-17">
      <ul className="container-page flex gap-7 overflow-x-auto scrollbar-none">
        {items.map(({ id, label }) => (
          <li key={id}>
            <a
              href={`#${id}`}
              aria-current={current === id ? "true" : undefined}
              className={cn(
                "flex min-h-12 items-center border-b-2 text-sm font-medium whitespace-nowrap transition-colors focus-visible:-outline-offset-2",
                current === id ? "border-primary-600 text-primary-700" : "border-transparent text-ink-muted hover:text-ink",
              )}
            >
              {label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
