"use client";

import { ArrowRight, Calendar, ChevronLeft, ChevronRight, Pause, Play } from "lucide-react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore, type PointerEvent } from "react";
import { cn } from "@/lib/cn";
import motion from "../motion.module.css";

gsap.registerPlugin(ScrollTrigger);

const slides = [
  {
    image: "/images/hero/consult.webp",
    position: "object-[70%_25%] md:object-[60%_22%]",
    text: "Xem phí khám và giờ còn trống trước khi đặt cho bạn hoặc người thân.",
    link: { href: "/dat-lich", label: "Đặt lịch ngay" },
  },
  {
    image: "/images/facility/lobby.webp",
    position: "object-center",
    text: "Đến đúng giờ đã hẹn, đưa mã QR tại quầy, không cần xếp hàng lấy số.",
    link: { href: "/huong-dan/quy-trinh", label: "Xem quy trình khám" },
  },
  {
    image: "/images/facility/building.webp",
    position: "object-center",
    text: "Tìm chuyên khoa và bác sĩ phù hợp trước khi đến bệnh viện.",
    link: { href: "/chuyen-khoa", label: "Xem chuyên khoa" },
  },
  {
    image: "/images/articles/tre-sot.webp",
    position: "object-[55%_30%]",
    text: "Thêm hồ sơ con và bố mẹ để đặt lịch cho cả nhà trong một tài khoản.",
    link: { href: "/tai-khoan/ho-so", label: "Thêm hồ sơ người thân" },
  },
];

const INTERVAL_MS = 6000;
const REDUCED = "(prefers-reduced-motion: reduce)";

function subscribeReduced(onChange: () => void) {
  const query = window.matchMedia(REDUCED);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

const controlClasses = "flex size-11 items-center justify-center rounded-full border border-line-strong bg-surface text-ink transition-colors hover:border-primary-600 hover:text-primary-700";

function SlideImages({ index, sizes }: { index: number; sizes: string }) {
  return slides.map((slide, position) => (
    <Image
      key={slide.image}
      src={slide.image}
      alt=""
      fill
      preload={position === 0}
      quality={85}
      sizes={sizes}
      className={cn("object-cover transition-[opacity,scale] duration-1000 ease-out dark:brightness-75", slide.position, position === index ? "scale-100 opacity-100" : "scale-105 opacity-0")}
    />
  ));
}

/** Banner trang chủ: 4 ảnh tự chuyển, dừng khi rê chuột, đang chọn bằng bàn phím hoặc người dùng bấm dừng. */
export function HeroSlider() {
  const [index, setIndex] = useState(0);
  const [stopped, setStopped] = useState(false);
  const [held, setHeld] = useState(false);
  const reduced = useSyncExternalStore(subscribeReduced, () => window.matchMedia(REDUCED).matches, () => false);
  const playing = !stopped && !held && !reduced;
  const section = useRef<HTMLElement>(null);
  const swipeFrom = useRef<number | null>(null);
  const go = (next: number) => setIndex((next + slides.length) % slides.length);

  useEffect(() => {
    if (!playing) return;
    // Thẻ trình duyệt đang ẩn thì không chuyển, để khi quay lại không bị nhảy cóc.
    const timer = window.setInterval(() => {
      if (!document.hidden) setIndex((current) => (current + 1) % slides.length);
    }, INTERVAL_MS);
    return () => window.clearInterval(timer);
    // `index` để bấm tay xong thì đếm lại từ đầu.
  }, [playing, index]);

  // Ảnh trôi chậm hơn chữ khi cuộn qua banner.
  useEffect(() => {
    const node = section.current;
    if (!node) return;
    const media = gsap.matchMedia();
    media.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.to(node.querySelectorAll("[data-parallax]"), { yPercent: 14, ease: "none", scrollTrigger: { trigger: node, start: "top top", end: "bottom top", scrub: true } });
    });
    return () => media.revert();
  }, []);

  function swipeEnd(event: PointerEvent) {
    const from = swipeFrom.current;
    swipeFrom.current = null;
    if (from === null || Math.abs(event.clientX - from) < 50) return;
    go(index + (event.clientX < from ? 1 : -1));
  }

  return (
    <section
      ref={section}
      aria-labelledby="hero-title"
      aria-roledescription="trình chiếu"
      className="relative isolate overflow-hidden bg-primary-50"
      onMouseEnter={() => setHeld(true)}
      onMouseLeave={() => setHeld(false)}
      onFocus={() => setHeld(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setHeld(false);
      }}
      onPointerDown={(event) => {
        if (event.pointerType === "touch") swipeFrom.current = event.clientX;
      }}
      onPointerUp={swipeEnd}
    >
      <div aria-hidden className="absolute inset-y-0 right-0 -z-10 hidden w-[62%] overflow-hidden md:block">
        <div data-parallax className="absolute inset-0">
          <SlideImages index={index} sizes="62vw" />
        </div>
        <div className="absolute inset-0 bg-linear-to-r from-primary-50 via-primary-50/70 via-22% to-transparent to-55%" />
      </div>
      <div className={cn("container-page pt-9 pb-7 md:pt-14 md:pb-44 lg:pt-20 lg:pb-52", motion.enter)}>
        <p className="eyebrow flex items-center gap-2.5 text-ink">
          <Calendar aria-hidden className="size-4.5 text-primary-600" />
          Đặt khám trực tuyến
        </p>
        <h1 id="hero-title" className="mt-4 text-4xl font-bold tracking-tight lg:mt-6 lg:text-6xl">
          Chọn bác sĩ.
          <span className="block text-primary-600">Đặt giờ khám.</span>
        </h1>
        {/* Các lời dẫn chồng lên nhau trong một ô lưới nên đổi ảnh không làm trang nhảy chiều cao. */}
        <div className="mt-4 grid max-w-sm lg:mt-6" aria-live={playing ? "off" : "polite"}>
          {slides.map((slide, position) => (
            <div key={slide.image} data-testid={`hero-slide-${position + 1}`} className={cn("transition-[opacity,visibility] duration-700 [grid-area:1/1]", position === index ? "visible opacity-100" : "invisible opacity-0")}>
              <p className="text-ink-muted lg:text-lg">{slide.text}</p>
              <Link href={slide.link.href} className="group touch-target mt-3 inline-flex items-center gap-1.5 rounded-sm text-sm font-semibold text-primary-700 underline-offset-4 hover:underline">
                {slide.link.label}
                <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-1" />
              </Link>
            </div>
          ))}
        </div>
        <div role="group" aria-label="Điều khiển banner" className="mt-5 flex items-center gap-2">
          <button type="button" aria-label="Ảnh trước" className={controlClasses} onClick={() => go(index - 1)}>
            <ChevronLeft aria-hidden className="size-5" />
          </button>
          <span className="flex items-center">
            {slides.map((slide, position) => (
              <button key={slide.image} type="button" aria-label={`Ảnh ${position + 1}`} aria-current={position === index || undefined} className="group flex h-11 min-w-7 items-center justify-center" onClick={() => go(position)}>
                <span aria-hidden className={cn("h-2.5 rounded-full transition-all duration-500", position === index ? "w-7 bg-primary-600" : "w-2.5 bg-line-strong group-hover:bg-primary-400")} />
              </button>
            ))}
          </span>
          <button type="button" aria-label="Ảnh sau" className={controlClasses} onClick={() => go(index + 1)}>
            <ChevronRight aria-hidden className="size-5" />
          </button>
          {!reduced && (
            <button type="button" aria-label={stopped ? "Chạy trình chiếu" : "Dừng trình chiếu"} className={controlClasses} onClick={() => setStopped(!stopped)}>
              {stopped ? <Play aria-hidden className="size-4" /> : <Pause aria-hidden className="size-4" />}
            </button>
          )}
        </div>
      </div>
      <div aria-hidden className="relative h-60 overflow-hidden md:hidden">
        <SlideImages index={index} sizes="100vw" />
        <div className="absolute inset-0 bg-linear-to-b from-primary-50 to-transparent to-35%" />
      </div>
    </section>
  );
}
