import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// Khai thêm các tên token không có trong Tailwind gốc để gộp lớp đúng.
const twMerge = extendTailwindMerge({
  extend: { theme: { text: ["13"], radius: ["8", "16"] } },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
