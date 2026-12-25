"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Building2, Clock, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { errorMessage } from "@/lib/errors";
import { useSetMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";

export const CHAT_STATUS_KEY = ["chat", "status"] as const;

const facts = [
  { icon: Building2, text: "Nội dung chat được gửi tới Anthropic, công ty làm ra mô hình Claude, để soạn câu trả lời." },
  { icon: ShieldCheck, text: "Số điện thoại, căn cước, mã thẻ BHYT và email được che trước khi gửi." },
  { icon: Clock, text: "Anthropic có thể lưu nội dung tới 30 ngày. Bạn tắt lại được ở Cài đặt tài khoản." },
];

interface ConsentDialogProps {
  open: boolean;
  /** Đóng mà chưa chọn: tin nhắn quay lại ô nhập. */
  onDismiss: () => void;
  onDecided: (accepted: boolean) => void;
}

/** Hỏi trước lượt Claude đầu tiên. Từ chối vẫn dùng được trợ lý ở chế độ cơ bản. */
export function ConsentDialog({ open, onDismiss, onDecided }: ConsentDialogProps) {
  const client = useQueryClient();
  const setMe = useSetMe();
  const decide = useMutation({
    mutationFn: (accepted: boolean) => api.post("/me/ai-consent", { body: { accepted } }),
    onSuccess: async ({ me }, accepted) => {
      setMe(me);
      await client.invalidateQueries({ queryKey: CHAT_STATUS_KEY });
      onDecided(accepted);
    },
  });
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => !next && onDismiss()}
      dismissible={!decide.isPending}
      title="Cho phép dùng trợ lý Claude?"
      description="Trợ lý hiểu câu hỏi tự nhiên hơn khi dùng Claude. Bạn chọn một lần."
      data-testid="ai-consent"
      footer={
        <>
          <Button variant="secondary" disabled={decide.isPending} onClick={() => decide.mutate(false)} data-testid="ai-consent-decline">
            Dùng chế độ cơ bản
          </Button>
          <Button loading={decide.isPending} onClick={() => decide.mutate(true)} data-testid="ai-consent-accept">
            Đồng ý
          </Button>
        </>
      }
    >
      <ul className="flex flex-col gap-3 text-sm">
        {facts.map(({ icon: Icon, text }) => (
          <li key={text} className="flex gap-3">
            <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary-600" strokeWidth={1.75} />
            {text}
          </li>
        ))}
      </ul>
      <p className="mt-4 text-sm">
        <Link href="/bao-mat" target="_blank" className="font-medium text-primary-700 underline-offset-4 hover:underline">
          Đọc chính sách bảo mật
        </Link>
      </p>
      {decide.isError && (
        <Alert tone="danger" className="mt-4">
          {errorMessage(decide.error)}
        </Alert>
      )}
    </Dialog>
  );
}
