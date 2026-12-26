"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api, isApiError } from "@/lib/api/client";
import { applyFormError } from "@/lib/errors";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { PasswordInput } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
import { newPasswordField } from "./fields";
import { PasswordRules } from "./password-rules";

const passwordSchema = z
  .object({ current_password: z.string().min(1, "Hãy nhập mật khẩu hiện tại"), new_password: newPasswordField, confirm: z.string() })
  .refine((values) => values.new_password === values.confirm, { path: ["confirm"], message: "Hai mật khẩu chưa giống nhau" });
const emptyPasswords = { current_password: "", new_password: "", confirm: "" };

/** Đổi mật khẩu khi đã đăng nhập, dùng chung cho bệnh nhân và nhân viên. */
export function ChangePasswordForm({ currentLabel = "Mật khẩu hiện tại", onChanged }: { currentLabel?: string; onChanged?: () => void }) {
  const [formError, setFormError] = useState<string | null>(null);
  const { register, control, handleSubmit, setError, reset, formState } = useForm({ resolver: zodResolver(passwordSchema), defaultValues: emptyPasswords });
  const { errors, isSubmitting } = formState;
  const password = useWatch({ control, name: "new_password" });

  async function submit({ current_password, new_password }: z.infer<typeof passwordSchema>) {
    setFormError(null);
    try {
      await api.post("/me/change-password", { body: { current_password, new_password } });
      reset(emptyPasswords);
      toast.success("Đã đổi mật khẩu", { description: "Các thiết bị khác đã bị đăng xuất." });
      onChanged?.();
    } catch (error) {
      if (isApiError(error, "INVALID_CREDENTIALS")) setError("current_password", { message: "Mật khẩu hiện tại không đúng" }, { shouldFocus: true });
      else setFormError(applyFormError(error, setError, ["current_password", "new_password"]));
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label={currentLabel} error={errors.current_password?.message}>
        <PasswordInput {...register("current_password")} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Mật khẩu mới" error={errors.new_password?.message}>
          <PasswordInput autoComplete="new-password" {...register("new_password")} />
        </Field>
        <Field label="Nhập lại mật khẩu mới" error={errors.confirm?.message}>
          <PasswordInput autoComplete="new-password" {...register("confirm")} />
        </Field>
      </div>
      <PasswordRules value={password} />
      <Button type="submit" variant="secondary" loading={isSubmitting} className="w-fit">
        Đổi mật khẩu
      </Button>
    </form>
  );
}
