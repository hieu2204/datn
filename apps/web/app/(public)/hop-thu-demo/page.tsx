import { Mail } from "lucide-react";
import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Mailbox } from "@/features/public/mailbox";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Hộp thư demo" };

export default function MailboxPage() {
  return (
    <div className="container-page flex flex-col gap-5 py-6 lg:py-8">
      <PageHeader title="Hộp thư demo" icon={Mail} size="lg" />
      <Alert tone="info">Trang này chỉ dành cho bản demo: giữ bản sao mọi thư hệ thống tạo ra, và ai mở trang cũng xem được. Đừng dùng thông tin thật.</Alert>
      <Mailbox />
    </div>
  );
}
