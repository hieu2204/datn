import { Mail } from "lucide-react";
import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Mailbox } from "@/features/public/mailbox";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Hộp thư giả" };

export default function MailboxPage() {
  return (
    <div className="container-page flex flex-col gap-5 py-6 lg:py-8">
      <PageHeader title="Hộp thư giả" icon={Mail} size="lg" />
      <Alert tone="info">Bản demo không gửi email thật. Mọi thư của hệ thống nằm ở đây và ai mở trang này cũng xem được.</Alert>
      <Mailbox />
    </div>
  );
}
