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
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { consentFields, HealthConsent, TermsConsent } from "./consent-field";
import { emailField, fullNameField, newPasswordField, normalizePhone, phoneField } from "./fields";
import { GoogleButton } from "./google-button";
import { otpPath, saveOtpRequest } from "./otp-request";
import { PasswordRules } from "./password-rules";
import { useLeaveWhenSignedIn } from "./use-after-login";

const schema = z.object({
  full_name: fullNameField,
  email: emailField,
  phone: phoneField,
  password: newPasswordField,
  ...consentFields,
});
type Values = z.infer<typeof schema>;

const linkClasses = "font-semibold text-primary-700 underline-offset-4 hover:underline";

export function RegisterForm({ next, googleEnabled }: { next: string | null; googleEnabled: boolean }) {
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const leaving = useLeaveWhenSignedIn(next);
  const { register, control, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { full_name: "", email: "", phone: "", password: "", consent: false, health_consent: false },
  });
  const { errors, isSubmitting, isSubmitSuccessful } = formState;
  const password = useWatch({ control, name: "password" });

  async function submit({ phone, ...values }: Values) {
    setFormError(null);
    try {
      saveOtpRequest(await api.post("/auth/register", { body: { ...values, phone: normalizePhone(phone), consent: true, health_consent: true } }), "register");
      router.push(otpPath("register", next));
    } catch (error) {
      const message = applyFormError(error, setError, ["full_name", "email", "phone", "password", "consent", "health_consent"]);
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
      <div className="flex flex-col gap-2">
        <Controller control={control} name="consent" render={({ field }) => <TermsConsent checked={field.value} onChange={field.onChange} error={errors.consent?.message} />} />
        <Controller control={control} name="health_consent" render={({ field }) => <HealthConsent checked={field.value} onChange={field.onChange} error={errors.health_consent?.message} />} />
      </div>
      <Button type="submit" size="lg" fullWidth loading={isSubmitting || isSubmitSuccessful || leaving}>
        Đăng ký
      </Button>
      <GoogleButton next={next} enabled={googleEnabled} />
      <p className="text-sm text-ink-muted">
        Đã có tài khoản?{" "}
        <Link href={next ? `/dang-nhap?next=${encodeURIComponent(next)}` : "/dang-nhap"} className={`touch-target ${linkClasses}`}>
          Đăng nhập
        </Link>
      </p>
    </form>
  );
}
