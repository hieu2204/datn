"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Lock, Mail } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import { applyFormError } from "@/lib/errors";
import { useSetMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { emailField } from "./fields";
import { useLeaveWhenSignedIn } from "./use-after-login";

const schema = z.object({ email: emailField, password: z.string().min(1, "Hãy nhập mật khẩu") });
type Values = z.infer<typeof schema>;

/** Cổng riêng của nhân viên: chỉ email và mật khẩu, không ghi nhớ đăng nhập, không có đường tự đăng ký. */
export function StaffLoginForm({ next }: { next: string | null }) {
  const setMe = useSetMe();
  const leaving = useLeaveWhenSignedIn(next);
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, setError, setFocus, resetField, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "" },
  });
  const { errors, isSubmitting } = formState;

  async function submit(values: Values) {
    setFormError(null);
    try {
      setMe((await api.post("/auth/staff/login", { body: values })).me);
    } catch (error) {
      setFormError(applyFormError(error, setError, ["email", "password"]));
      resetField("password");
      setFocus("password");
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Email công việc" error={errors.email?.message}>
        <Input type="email" inputMode="email" autoComplete="email" icon={<Mail />} {...register("email")} />
      </Field>
      <Field label="Mật khẩu" error={errors.password?.message}>
        <PasswordInput icon={<Lock />} {...register("password")} />
      </Field>
      <Button type="submit" size="lg" fullWidth loading={isSubmitting || leaving}>
        Đăng nhập
      </Button>
      <p className="rounded-md bg-muted p-4 text-13 text-ink-muted">Phiên làm việc tự kết thúc sau 30 phút không thao tác. Quên mật khẩu, hãy liên hệ bộ phận kỹ thuật của bệnh viện.</p>
    </form>
  );
}
