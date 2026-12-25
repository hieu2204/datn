"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Lock, Mail, Phone, User } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import { applyFormError } from "@/lib/errors";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { emailField, fullNameField, newPasswordField, normalizePhone, phoneField } from "./fields";
import { otpPath, saveOtpRequest } from "./otp-request";
import { PasswordRules } from "./password-rules";
import { useLeaveWhenSignedIn } from "./use-after-login";

const schema = z.object({
  full_name: fullNameField,
  email: emailField,
  phone: phoneField,
  password: newPasswordField,
  consent: z.boolean().refine(Boolean, "Bạn cần đồng ý để tạo tài khoản"),
});
type Values = z.infer<typeof schema>;

const linkClasses = "font-semibold text-primary-700 underline-offset-4 hover:underline";

export function RegisterForm({ next }: { next: string | null }) {
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const leaving = useLeaveWhenSignedIn(next);
  const { register, control, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { full_name: "", email: "", phone: "", password: "", consent: false },
  });
  const { errors, isSubmitting, isSubmitSuccessful } = formState;
  const password = useWatch({ control, name: "password" });

  async function submit({ phone, ...values }: Values) {
    setFormError(null);
    try {
      saveOtpRequest(await api.post("/auth/register", { body: { ...values, phone: normalizePhone(phone), consent: true } }), "register");
      router.push(otpPath("register", next));
    } catch (error) {
      const message = applyFormError(error, setError, ["full_name", "email", "phone", "password", "consent"]);
      setFormError(message);
      setError("root", { message: message ?? "" });
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Họ và tên" required error={errors.full_name?.message}>
        <Input autoComplete="name" placeholder="Nguyễn Văn An" icon={<User />} {...register("full_name")} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Email" required error={errors.email?.message}>
          <Input type="email" inputMode="email" autoComplete="email" placeholder="ten@example.com" icon={<Mail />} {...register("email")} />
        </Field>
        <Field label="Số điện thoại" required error={errors.phone?.message}>
          <Input type="tel" inputMode="tel" autoComplete="tel" placeholder="0901234567" icon={<Phone />} {...register("phone")} />
        </Field>
      </div>
      <div className="flex flex-col gap-2">
        <Field label="Mật khẩu" required error={errors.password?.message}>
          <PasswordInput autoComplete="new-password" icon={<Lock />} {...register("password")} />
        </Field>
        <PasswordRules value={password} />
      </div>
      <Controller
        control={control}
        name="consent"
        render={({ field }) => (
          <div>
            <Checkbox
              checked={field.value}
              onCheckedChange={field.onChange}
              aria-invalid={Boolean(errors.consent) || undefined}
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
            {errors.consent && (
              <p role="alert" className="mt-1 text-13 text-danger">
                {errors.consent.message}
              </p>
            )}
          </div>
        )}
      />
      <Button type="submit" size="lg" fullWidth loading={isSubmitting || isSubmitSuccessful || leaving}>
        Đăng ký
      </Button>
      <p className="text-sm text-ink-muted">
        Đã có tài khoản?{" "}
        <Link href={next ? `/dang-nhap?next=${encodeURIComponent(next)}` : "/dang-nhap"} className={`touch-target ${linkClasses}`}>
          Đăng nhập
        </Link>
      </p>
    </form>
  );
}
