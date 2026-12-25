import { Baby, Bone, Brain, Droplets, Ear, Eye, Hand, HeartPulse, Leaf, Stethoscope, TestTube, Utensils, Venus } from "lucide-react";
import type { ComponentType, SVGProps } from "react";
import { cn } from "@/lib/cn";

type IconComponent = ComponentType<SVGProps<SVGSVGElement>>;

const strokeProps = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round",
  strokeLinejoin: "round",
} as const;

// lucide chưa có phổi và răng: vẽ thêm theo cùng lưới 24px, nét 2px.
function Lungs(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...strokeProps} {...props}>
      <path d="M12 3v8" />
      <path d="M12 11 9 13.5" />
      <path d="m12 11 3 2.5" />
      <path d="M9 8.5C9 7 8.3 6 7.2 6 4.6 6 2.5 12 2.5 17c0 2.2 1 3.5 2.7 3.5C7.5 20.5 9 19 9 16.5Z" />
      <path d="M15 8.5C15 7 15.7 6 16.8 6c2.6 0 4.7 6 4.7 11 0 2.2-1 3.5-2.7 3.5-2.3 0-3.8-1.5-3.8-4Z" />
    </svg>
  );
}

function Tooth(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...strokeProps} {...props}>
      <path d="M12 5.5C10.5 4.3 8.9 3.5 7.3 3.5 4.9 3.5 3.5 5.4 3.5 8c0 2.3 1 3.7 1.5 5.8.5 2.2.5 6.7 2.7 6.7 2.3 0 1.7-6 4.3-6s2 6 4.3 6c2.2 0 2.2-4.5 2.7-6.7.5-2.1 1.5-3.5 1.5-5.8 0-2.6-1.4-4.5-3.8-4.5-1.6 0-3.2.8-4.7 2Z" />
    </svg>
  );
}

// Tên lớp phải viết nguyên để Tailwind quét được.
const departments: Record<string, { icon: IconComponent; tile: string }> = {
  "tim-mach": { icon: HeartPulse, tile: "bg-(--dept-tim-mach-bg) text-(--dept-tim-mach-fg)" },
  "tai-mui-hong": { icon: Ear, tile: "bg-(--dept-tai-mui-hong-bg) text-(--dept-tai-mui-hong-fg)" },
  nhi: { icon: Baby, tile: "bg-(--dept-nhi-bg) text-(--dept-nhi-fg)" },
  "da-lieu": { icon: Hand, tile: "bg-(--dept-da-lieu-bg) text-(--dept-da-lieu-fg)" },
  "tieu-hoa": { icon: Utensils, tile: "bg-(--dept-tieu-hoa-bg) text-(--dept-tieu-hoa-fg)" },
  "co-xuong-khop": { icon: Bone, tile: "bg-(--dept-co-xuong-khop-bg) text-(--dept-co-xuong-khop-fg)" },
  mat: { icon: Eye, tile: "bg-(--dept-mat-bg) text-(--dept-mat-fg)" },
  "rang-ham-mat": { icon: Tooth, tile: "bg-(--dept-rang-ham-mat-bg) text-(--dept-rang-ham-mat-fg)" },
  "than-kinh": { icon: Brain, tile: "bg-(--dept-than-kinh-bg) text-(--dept-than-kinh-fg)" },
  "san-phu-khoa": { icon: Venus, tile: "bg-(--dept-san-phu-khoa-bg) text-(--dept-san-phu-khoa-fg)" },
  "noi-tong-quat": { icon: Stethoscope, tile: "bg-(--dept-noi-tong-quat-bg) text-(--dept-noi-tong-quat-fg)" },
  "ho-hap": { icon: Lungs, tile: "bg-(--dept-ho-hap-bg) text-(--dept-ho-hap-fg)" },
  "noi-tiet": { icon: Droplets, tile: "bg-(--dept-noi-tiet-bg) text-(--dept-noi-tiet-fg)" },
  "than-tiet-nieu": { icon: TestTube, tile: "bg-(--dept-than-tiet-nieu-bg) text-(--dept-than-tiet-nieu-fg)" },
  "yhct-phcn": { icon: Leaf, tile: "bg-(--dept-yhct-phcn-bg) text-(--dept-yhct-phcn-fg)" },
};

const fallback = { icon: Stethoscope as IconComponent, tile: "bg-primary-50 text-primary-600" };

const sizes = { sm: "size-9 rounded-8 [&_svg]:size-4.5", md: "size-11 rounded-md [&_svg]:size-5.5", lg: "size-14 rounded-16 [&_svg]:size-7" };

interface DeptIconProps {
  /** id khoa, ví dụ "tim-mach". */
  id: string;
  size?: keyof typeof sizes;
  /** `plain`: chỉ icon màu xanh chủ đạo, không ô nền (danh sách khoa ở trang chủ). */
  appearance?: "tile" | "plain";
  className?: string;
}

export function DeptIcon({ id, size = "md", appearance = "tile", className }: DeptIconProps) {
  const { icon: Icon, tile } = departments[id] ?? fallback;
  if (appearance === "plain") return <Icon aria-hidden className={cn("size-6 shrink-0 text-primary-600", className)} strokeWidth={1.75} />;
  return (
    <span aria-hidden className={cn("inline-flex shrink-0 items-center justify-center", sizes[size], tile, className)}>
      <Icon />
    </span>
  );
}
