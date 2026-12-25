import { ClipboardList } from "lucide-react";
import type { Metadata } from "next";
import { GuidePage } from "@/features/public/guide-page";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Quy trình khám bệnh" };

export default function ProcessGuidePage() {
  return (
    <GuidePage
      guideId="quy-trinh-kham"
      title="Quy trình khám bệnh"
      description="Từ lúc đến quầy tiếp đón tới khi nhận thuốc, theo từng bước."
      icon={ClipboardList}
      image="/images/facility/lobby.webp"
      next={{ href: "/huong-dan/bhyt", label: "Xem hướng dẫn khám BHYT" }}
    />
  );
}
