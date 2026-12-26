import Link from "next/link";
import type { ReactNode } from "react";
import { z } from "zod";
import { SUPPORT_EMAIL } from "@/lib/site";
import { Checkbox } from "@/components/ui/choice";

const linkClasses = "font-semibold text-primary-700 underline-offset-4 hover:underline";

/** Hai lời đồng ý tách riêng: dữ liệu sức khỏe là dữ liệu nhạy cảm, không gộp chung với điều khoản. */
export const consentFields = {
  consent: z.boolean().refine(Boolean, "Bạn cần đồng ý để tạo tài khoản"),
  health_consent: z.boolean().refine(Boolean, "Bạn cần đồng ý cho xử lý dữ liệu sức khỏe thì mới đặt lịch được"),
};

interface ConsentFieldProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  error?: string;
}

function ConsentBox({ checked, onChange, error, label, description, testId }: ConsentFieldProps & { label: ReactNode; description?: ReactNode; testId: string }) {
  return (
    <div>
      <Checkbox checked={checked} onCheckedChange={onChange} aria-invalid={Boolean(error) || undefined} label={label} description={description} data-testid={testId} />
      {error && (
        <p role="alert" className="mt-1 text-13 text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

export function TermsConsent(props: ConsentFieldProps) {
  return (
    <ConsentBox
      {...props}
      testId="consent-terms"
      label={
        <>
          Tôi đồng ý với{" "}
          <Link href="/dieu-khoan" target="_blank" className={linkClasses}>
            Điều khoản sử dụng
          </Link>
        </>
      }
    />
  );
}

export function HealthConsent(props: ConsentFieldProps) {
  return (
    <ConsentBox
      {...props}
      testId="consent-health"
      label="Tôi đồng ý cho An Tâm xử lý dữ liệu sức khỏe của tôi"
      description={
        <>
          Đây là dữ liệu cá nhân nhạy cảm, gồm lý do khám, thẻ BHYT và ghi chú của bác sĩ. Chỉ dùng để đặt lịch, tiếp đón và khám cho bạn. Muốn rút lại, gửi thư tới {SUPPORT_EMAIL}.{" "}
          <Link href="/bao-mat" target="_blank" className={linkClasses}>
            Chính sách bảo mật
          </Link>
        </>
      }
    />
  );
}
