import { Shield } from "lucide-react";
import type { Metadata } from "next";
import { GuidePage } from "@/features/public/guide-page";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Khám bảo hiểm y tế" };

export default function InsuranceGuidePage() {
  return (
    <GuidePage
      guideId="bhyt-2025"
      title="Khám bảo hiểm y tế"
      description="Giấy tờ cần mang, chuyển tuyến và phần chi phí bạn tự trả."
      icon={Shield}
      image="/images/articles/bhyt.webp"
      next={{ href: "/huong-dan/quy-trinh", label: "Xem quy trình khám bệnh" }}
    />
  );
}
