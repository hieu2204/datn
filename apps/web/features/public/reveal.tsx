"use client";

import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useEffect, useRef, type ReactNode } from "react";

gsap.registerPlugin(ScrollTrigger);

interface RevealProps {
  children: ReactNode;
  className?: string;
  /** Thẻ HTML bao ngoài, để làm luôn lưới hoặc danh sách. */
  as?: "div" | "ul" | "ol";
  /** true: từng phần tử con hiện lần lượt; false: cả khối hiện một lần. */
  stagger?: boolean;
}

/**
 * Khối trượt lên và hiện dần khi cuộn tới (GSAP ScrollTrigger). Máy chủ vẫn trả nội dung đầy đủ;
 * khối đã nằm trong tầm mắt thì để yên để không chớp. Người chọn giảm chuyển động không thấy hiệu ứng.
 */
export function Reveal({ children, className, as: Tag = "div", stagger = false }: RevealProps) {
  const ref = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const media = gsap.matchMedia();
    media.add("(prefers-reduced-motion: no-preference)", () => {
      if (node.getBoundingClientRect().top < window.innerHeight) return;
      // Chỉ đổi độ mờ, không ẩn hẳn: trình đọc màn hình và phím Tab vẫn tới được nội dung.
      gsap.from(stagger ? Array.from(node.children) : node, {
        opacity: 0,
        y: 48,
        duration: 0.9,
        ease: "power3.out",
        stagger: 0.12,
        clearProps: "opacity,transform",
        scrollTrigger: { trigger: node, start: "top 85%", once: true },
      });
    });
    // Nội dung tải sau làm trang dài thêm: tính lại vị trí kích hoạt.
    ScrollTrigger.refresh();
    return () => media.revert();
  }, [stagger]);

  return (
    <Tag
      ref={(element: HTMLElement | null) => {
        ref.current = element;
      }}
      className={className}
    >
      {children}
    </Tag>
  );
}
