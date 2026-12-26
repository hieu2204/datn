import { MessageCircle } from "lucide-react";
import Form from "next/form";
import Link from "next/link";
import { cn } from "@/lib/cn";
import { EMERGENCY_TEXT } from "@/lib/site";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const SYMPTOMS = ["Đau đầu", "Ho kéo dài", "Đau bụng", "Đau ngực", "Phát ban, ngứa", "Trẻ bị sốt"];

/** Ô hỏi trợ lý: là biểu mẫu GET thật nên chạy cả khi JavaScript chưa tải xong. */
export function AskAiForm({ className }: { className?: string }) {
  return (
    <div className={className}>
      <Form action="/tro-ly" className="flex flex-col gap-2.5 rounded-16 border border-line bg-surface p-2 shadow-sm transition-[border-color,box-shadow] focus-within:border-primary-600 focus-within:shadow-md sm:flex-row">
        <Input
          name="q"
          required
          maxLength={500}
          autoComplete="off"
          aria-label="Mô tả vấn đề sức khỏe"
          placeholder="Ví dụ: đau đầu ba ngày, hơi buồn nôn"
          className="h-12 border-transparent bg-transparent hover:border-transparent focus-visible:border-transparent focus-visible:ring-0 lg:text-base"
        />
        <Button type="submit" size="lg" className="sm:px-5">
          <MessageCircle aria-hidden />
          Hỏi An Tâm AI
        </Button>
      </Form>
      <ul aria-label="Triệu chứng hay gặp" className="mt-4 flex flex-wrap gap-2.5">
        {SYMPTOMS.map((symptom) => (
          <li key={symptom}>
            <Link
              href={`/tro-ly?q=${encodeURIComponent(symptom)}`}
              className={cn(
                "inline-flex min-h-11 items-center rounded-full border border-line bg-surface px-4 text-sm font-medium shadow-xs lg:min-h-9",
                "transition-[border-color,color,transform,box-shadow] hover:-translate-y-0.5 hover:border-primary-600 hover:text-primary-700 hover:shadow-sm",
              )}
            >
              {symptom}
            </Link>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-13 text-ink-muted">
        Gợi ý chỉ để tham khảo, không thay thế chẩn đoán. Nếu khó thở, đau ngực dữ dội hoặc ngất, hãy gọi {EMERGENCY_TEXT} ngay.
      </p>
    </div>
  );
}
