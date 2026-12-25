import Link from "next/link";
import { Checkbox } from "@/components/ui/choice";

const linkClasses = "font-semibold text-primary-700 underline-offset-4 hover:underline";

interface ConsentFieldProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  error?: string;
}

/** Đồng ý điều khoản, bắt buộc với mọi cách tạo tài khoản. */
export function ConsentField({ checked, onChange, error }: ConsentFieldProps) {
  return (
    <div>
      <Checkbox
        checked={checked}
        onCheckedChange={onChange}
        aria-invalid={Boolean(error) || undefined}
        label={
          <>
            Tôi đồng ý với{" "}
            <Link href="/dieu-khoan" target="_blank" className={linkClasses}>
              Điều khoản sử dụng
            </Link>{" "}
            và cho phép xử lý dữ liệu sức khỏe theo{" "}
            <Link href="/bao-mat" target="_blank" className={linkClasses}>
              Chính sách bảo mật
            </Link>
          </>
        }
      />
      {error && (
        <p role="alert" className="mt-1 text-13 text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
