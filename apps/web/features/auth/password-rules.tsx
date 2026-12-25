import { Check, Circle } from "lucide-react";
import { cn } from "@/lib/cn";
import { passwordRules } from "./fields";

/** Các điều kiện của mật khẩu mới, sáng dần theo những gì đã gõ. */
export function PasswordRules({ value }: { value: string }) {
  return (
    <ul aria-label="Yêu cầu của mật khẩu" className="flex flex-wrap gap-x-4 gap-y-1">
      {passwordRules.map(({ label, test }) => {
        const met = test(value);
        const Icon = met ? Check : Circle;
        return (
          <li key={label} className={cn("flex items-center gap-1.5 text-13 transition-colors", met ? "text-success" : "text-ink-muted")}>
            <Icon aria-hidden className="size-3.5" strokeWidth={met ? 3 : 2} />
            {label}
            <span className="sr-only">{met ? ", đã đạt" : ", chưa đạt"}</span>
          </li>
        );
      })}
    </ul>
  );
}
