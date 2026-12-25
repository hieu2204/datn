"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { KeyRound, Lock, Mail } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api, isApiError } from "@/lib/api/client";
import { applyFormError } from "@/lib/errors";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { emailField, newPasswordField } from "./fields";
import { clearResetToken, otpPath, saveOtpRequest, useClearWhenDone, useResetToken } from "./otp-request";
import { PasswordRules } from "./password-rules";

const forgotSchema = z.object({ email: emailField });

export function ForgotPasswordForm() {
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState } = useForm({ resolver: zodResolver(forgotSchema), defaultValues: { email: "" } });

  async function submit({ email }: z.infer<typeof forgotSchema>) {
    setFormError(null);
    try {
      saveOtpRequest(await api.post("/auth/send-otp", { body: { email, purpose: "reset" } }), "reset");
      router.push(otpPath("reset"));
    } catch (error) {
      setFormError(applyFormError(error, setError, ["email"]));
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Email đã đăng ký" error={formState.errors.email?.message}>
        <Input type="email" inputMode="email" autoComplete="email" placeholder="ten@example.com" icon={<Mail />} {...register("email")} />
      </Field>
      <Button type="submit" size="lg" fullWidth loading={formState.isSubmitting}>
        Gửi mã xác thực
      </Button>
      <p className="text-sm text-ink-muted">
        Nhớ ra mật khẩu?{" "}
        <Link href="/dang-nhap" className="touch-target rounded-sm font-semibold text-primary-700 underline-offset-4 hover:underline">
          Đăng nhập
        </Link>
      </p>
    </form>
  );
}

const resetSchema = z
  .object({ new_password: newPasswordField, confirm: z.string() })
  .refine((values) => values.new_password === values.confirm, { path: ["confirm"], message: "Hai mật khẩu chưa giống nhau" });

export function ResetPasswordForm() {
  const router = useRouter();
  const token = useResetToken();
  const markDone = useClearWhenDone(clearResetToken);
  const [formError, setFormError] = useState<string | null>(null);
  const [expired, setExpired] = useState(false);
  const { register, control, handleSubmit, setError, formState } = useForm({ resolver: zodResolver(resetSchema), defaultValues: { new_password: "", confirm: "" } });
  const { errors, isSubmitting, isSubmitSuccessful } = formState;
  const password = useWatch({ control, name: "new_password" });

  async function submit({ new_password: newPassword }: z.infer<typeof resetSchema>) {
    setFormError(null);
    try {
      await api.post("/auth/reset-password", { body: { reset_token: token ?? "", new_password: newPassword } });
      toast.success("Đã đổi mật khẩu", { description: "Hãy đăng nhập bằng mật khẩu mới." });
      markDone();
      router.replace("/dang-nhap");
    } catch (error) {
      if (isApiError(error, "RESET_TOKEN_INVALID")) setExpired(true);
      const message = applyFormError(error, setError, ["new_password"]);
      setFormError(message);
      setError("root", { message: message ?? "" });
    }
  }

  if (token === undefined) {
    return (
      <LoadingRegion className="flex flex-col gap-5">
        <Skeleton className="h-16 rounded-md" />
        <Skeleton className="h-16 rounded-md" />
        <Skeleton className="h-12 rounded-md" />
      </LoadingRegion>
    );
  }
  if (!token || expired) {
    return (
      <EmptyState
        icon={KeyRound}
        className="px-0 py-4"
        title={expired ? "Phiên đặt lại mật khẩu đã hết hạn" : "Cần xác thực email trước"}
        description="Nhập email để nhận mã, sau đó bạn sẽ đặt được mật khẩu mới."
        action={
          <Button asChild>
            <Link href="/quen-mat-khau" onClick={clearResetToken}>
              Gửi mã mới
            </Link>
          </Button>
        }
      />
    );
  }
  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <div className="flex flex-col gap-2">
        <Field label="Mật khẩu mới" error={errors.new_password?.message}>
          <PasswordInput autoComplete="new-password" icon={<Lock />} {...register("new_password")} />
        </Field>
        <PasswordRules value={password} />
      </div>
      <Field label="Nhập lại mật khẩu mới" error={errors.confirm?.message}>
        <PasswordInput autoComplete="new-password" icon={<Lock />} {...register("confirm")} />
      </Field>
      <Button type="submit" size="lg" fullWidth loading={isSubmitting || isSubmitSuccessful}>
        Đổi mật khẩu
      </Button>
      <p className="text-13 text-ink-muted">Sau khi đổi, mọi thiết bị đang đăng nhập sẽ bị đăng xuất.</p>
    </form>
  );
}
