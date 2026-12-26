"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { EMERGENCY_TEXT } from "@/lib/site";
import { Alert } from "@/components/ui/alert";
import { EmergencyCallButtons } from "./emergency-calls";

const TYPING_PAUSE = 700;
const MIN_LENGTH = 4;

/**
 * Soát dấu hiệu nguy hiểm trong lý do khám khi người dùng ngừng gõ. Chỉ cảnh báo, không chặn đặt lịch;
 * lỗi mạng thì im lặng vì đây là lớp nhắc thêm, số cấp cứu luôn có ở đầu trang.
 */
export function TriageNotice({ reason }: { reason: string }) {
  const [text, setText] = useState(reason.trim());
  useEffect(() => {
    const timer = setTimeout(() => setText(reason.trim()), TYPING_PAUSE);
    return () => clearTimeout(timer);
  }, [reason]);
  const { data } = useQuery({
    queryKey: ["triage-check", text],
    queryFn: ({ signal }) => api.post("/triage/check", { body: { text }, signal }),
    enabled: text.length >= MIN_LENGTH,
    retry: false,
    staleTime: Infinity,
    // Lý do khám là dữ liệu sức khỏe: rời ô là bỏ khỏi bộ nhớ đệm.
    gcTime: 0,
  });
  if (!data || data.level === "normal" || text.length < MIN_LENGTH) return null;
  const red = data.level === "red";
  return (
    <Alert
      tone={red ? "danger" : "warning"}
      data-testid="triage-warning"
      title={red ? "Đây có thể là tình huống cấp cứu" : "Hãy để ý dấu hiệu nguy hiểm"}
      className="animate-fade-in"
      action={<EmergencyCallButtons />}
    >
      {data.message ?? `Nếu triệu chứng nặng lên đột ngột, hãy gọi ${EMERGENCY_TEXT}, hoặc đến khoa Cấp cứu gần nhất. Đừng chờ lịch khám.`}
    </Alert>
  );
}
