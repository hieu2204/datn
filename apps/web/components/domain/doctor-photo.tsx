"use client";

import Image from "next/image";
import { useState } from "react";
import { cn } from "@/lib/cn";
import { initials } from "@/lib/format";

interface DoctorPhotoProps {
  name: string;
  src: string | null;
  sizes: string;
  /** Phải định kích thước khung (bề rộng, tỉ lệ). */
  className?: string;
  priority?: boolean;
}

/** Ảnh chân dung chữ nhật; chưa có ảnh thì hiện chữ cái đầu trên nền chuyển màu. */
export function DoctorPhoto({ name, src, sizes, className, priority = false }: DoctorPhotoProps) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  const hasPhoto = src && src !== failedSrc;
  return (
    <div className={cn("relative shrink-0 overflow-hidden bg-hero", className)}>
      {hasPhoto ? (
        <Image src={src} unoptimized={src.startsWith("/api/")} alt={`Ảnh minh họa ${name}`} fill sizes={sizes} preload={priority} onError={() => setFailedSrc(src)} className="object-cover object-top" />
      ) : (
        <span aria-hidden className="flex h-full items-center justify-center text-5xl font-semibold text-primary-600">
          {initials(name)}
        </span>
      )}
    </div>
  );
}
