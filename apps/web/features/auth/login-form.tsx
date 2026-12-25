"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Lock, Mail } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import { applyFormError } from "@/lib/errors";
import { useSetMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { ArrowLink } from "@/features/public/section";
import { emailField } from "./fields";
import { GoogleButton } from "./google-button";
import { otpPath, saveOtpRequest } from "./otp-request";
import { useLeaveWhenSignedIn } from "./use-after-login";

const schema = z.object({ email: emailField, password: z.string().min(1, "Hãy nhập mật khẩu"), remember: z.boolean() });
type Values = z.infer<typeof schema>;

const linkClasses = "touch-target rounded-sm text-sm font-semibold text-primary-700 underline-offset-4 hover:underline";

/** Lý do máy chủ gửi về ở `?google=`. */
const googleErrors: Partial<Record<string, string>> = {
  "da-huy": "Bạn đã hủy đăng nhập bằng Google.",
  "het-han": "Lượt đăng nhập bằng Google đã hết hạn. Hãy thử lại.",
  "khong-ho-tro": "Chỉ dùng được tài khoản Google có địa chỉ Gmail hoặc Google Workspace. Hãy đăng nhập bằng email.",
  "khong-dung-duoc": "Không đăng nhập được bằng tài khoản Google này. Hãy dùng email và mật khẩu.",
  loi: "Chưa kết nối được với Google. Hãy thử lại sau hoặc đăng nhập bằng email.",
};

interface LoginFormProps {
  next: string | null;
  googleEnabled: boolean;
  googleError: string | null;
}

export function LoginForm({ next, googleEnabled, googleError }: LoginFormProps) {
  const router = useRouter();
  const setMe = useSetMe();
  const leaving = useLeaveWhenSignedIn(next);
  const [formError, setFormError] = useState<string | null>((googleError && googleErrors[googleError]) || null);
  const [sendingCode, setSendingCode] = useState(false);
  const { register, control, handleSubmit, trigger, getValues, setError, setFocus, resetField, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "", remember: false },
  });
  const { errors, isSubmitting } = formState;

  async function submit(values: Values) {
    setFormError(null);
    try {
      setMe((await api.post("/auth/login", { body: values })).me);
    } catch (error) {
      setFormError(applyFormError(error, setError, ["email", "password"]));
      resetField("password");
      setFocus("password");
    }
  }

  async function sendCode() {
    setFormError(null);
    if (!(await trigger("email", { shouldFocus: true }))) return;
    setSendingCode(true);
    try {
      const { email, remember } = getValues();
      saveOtpRequest(await api.post("/auth/send-otp", { body: { email: email.trim(), purpose: "login" } }), "login", remember);
      router.push(otpPath("login", next));
    } catch (error) {
      setFormError(applyFormError(error, setError, ["email"]));
      setSendingCode(false);
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Email" error={errors.email?.message}>
        <Input type="email" inputMode="email" autoComplete="email" placeholder="ten@example.com" icon={<Mail />} {...register("email")} />
      </Field>
      <Field label="Mật khẩu" error={errors.password?.message}>
        <PasswordInput icon={<Lock />} {...register("password")} />
      </Field>
      <div className="flex items-center justify-between gap-4">
        <Controller control={control} name="remember" render={({ field }) => <Checkbox label="Ghi nhớ đăng nhập" checked={field.value} onCheckedChange={field.onChange} />} />
        <Link href="/quen-mat-khau" className={linkClasses}>
          Quên mật khẩu?
        </Link>
      </div>
      <Button type="submit" size="lg" fullWidth loading={isSubmitting || leaving} disabled={sendingCode}>
        Đăng nhập
      </Button>
      <p className="flex items-center gap-4 text-13 text-ink-muted before:h-px before:flex-1 before:bg-line after:h-px after:flex-1 after:bg-line">hoặc</p>
      <GoogleButton next={next} enabled={googleEnabled} />
      <Button variant="secondary" size="lg" fullWidth className="max-sm:px-3 max-sm:text-sm" loading={sendingCode} disabled={isSubmitting || leaving} onClick={() => void sendCode()}>
        {!sendingCode && <Mail aria-hidden />}
        Đăng nhập bằng mã gửi qua email
      </Button>
      <p className="mt-1 text-sm text-ink-muted">
        Chưa có tài khoản?{" "}
        <Link href={next ? `/dang-ky?next=${encodeURIComponent(next)}` : "/dang-ky"} className={linkClasses}>
          Đăng ký ngay
        </Link>
      </p>
      <ArrowLink href="/bac-si">Tiếp tục xem bác sĩ không cần đăng nhập</ArrowLink>
      <p className="rounded-md bg-muted p-4 text-13 text-ink-muted">Nhân viên bệnh viện đăng nhập tại cùng trang này; hệ thống tự chuyển đến trang làm việc theo vai trò.</p>
    </form>
  );
}
