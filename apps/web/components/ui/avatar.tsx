"use client";

import Image from "next/image";
import { useState } from "react";
import { cn } from "@/lib/cn";
import { initials } from "@/lib/format";

const sizes = {
  xs: { box: "size-8 text-xs", px: 32 },
  sm: { box: "size-9 text-13", px: 36 },
  md: { box: "size-12 text-base", px: 48 },
  lg: { box: "size-18 text-xl", px: 72 },
  xl: { box: "size-24 text-2xl", px: 96 },
};

export type AvatarSize = keyof typeof sizes;

interface AvatarProps {
  name: string;
  src?: string | null;
  size?: AvatarSize;
  /** `primary`: chữ xanh trên nền xanh nhạt, dùng cho bác sĩ chưa có ảnh. */
  tone?: "muted" | "primary";
  className?: string;
}

/** Ảnh tròn; thiếu ảnh hoặc ảnh hỏng thì hiện chữ cái đầu. Tên phải nằm ở chữ bên cạnh nên ảnh là trang trí. */
export function Avatar({ name, src, size = "sm", tone = "muted", className }: AvatarProps) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  const { box, px } = sizes[size];
  const shared = cn("shrink-0 rounded-full", box);
  if (src && src !== failedSrc) {
    return <Image src={src} unoptimized={src.startsWith("/api/")} alt="" width={px} height={px} onError={() => setFailedSrc(src)} className={cn(shared, "bg-primary-50 object-cover", className)} />;
  }
  return (
    <span aria-hidden className={cn(shared, "inline-flex items-center justify-center font-semibold", tone === "primary" ? "bg-primary-50 text-primary-700" : "bg-muted text-ink", className)}>
      {initials(name)}
    </span>
  );
}
