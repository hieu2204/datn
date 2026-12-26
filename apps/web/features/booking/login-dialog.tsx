"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { Me } from "@/lib/api/types";
import { applyFormError } from "@/lib/errors";
import { useSetMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { Dialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { GoogleButton } from "@/features/auth/google-button";

const schema = z.object({
  email: z.email("Email chưa đúng, ví dụ ten@example.com"),
  password: z.string().min(1, "Hãy nhập mật khẩu"),
  remember: z.boolean(),
});
type Values = z.infer<typeof schema>;

const neverChanges = () => () => undefined;
/** Trang đang mở kèm bước và giờ đã chọn, để đăng ký xong quay lại đúng chỗ. */
const currentPath = () => window.location.pathname + window.location.search;

export function LoginForm({ onSuccess, submitLabel = "Đăng nhập" }: { onSuccess: (me: Me) => void; submitLabel?: string }) {
  const setMe = useSetMe();
  const here = useSyncExternalStore(neverChanges, currentPath, () => null);
  const [formError, setFormError] = useState<string | null>(null);
  const { register, control, handleSubmit, setError, resetField, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "", remember: false },
  });
  const { errors, isSubmitting } = formState;

  async function submit(values: Values) {
    setFormError(null);
    try {
      const { me } = await api.post("/auth/login", { body: values });
      setMe(me);
      onSuccess(me);
    } catch (error) {
      resetField("password");
      setFormError(applyFormError(error, setError, ["email", "password"]));
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        // Hộp thoại nằm trong cây React của trang: không để submit nổi lên biểu mẫu bên ngoài.
        event.stopPropagation();
        void handleSubmit(submit)(event);
      }}
      className="flex flex-col gap-4"
    >
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Email" error={errors.email?.message}>
        <Input type="email" autoComplete="email" inputMode="email" placeholder="ten@example.com" {...register("email")} />
      </Field>
      <Field
        label="Mật khẩu"
        error={errors.password?.message}
        action={
          <Link href="/quen-mat-khau" target="_blank" title="Mở ở tab mới, trang này giữ nguyên" className="touch-target rounded-sm text-13 font-medium text-primary-700 hover:underline">
            Quên mật khẩu?
          </Link>
        }
      >
        <PasswordInput {...register("password")} />
      </Field>
      <Controller
        control={control}
        name="remember"
        render={({ field }) => <Checkbox label="Ghi nhớ đăng nhập trên máy này" checked={field.value} onCheckedChange={field.onChange} />}
      />
      <Button type="submit" size="lg" fullWidth loading={isSubmitting}>
        {submitLabel}
      </Button>
      <GoogleButton />
      <p className="text-center text-sm text-ink-muted">
        Chưa có tài khoản?{" "}
        <Link href={here ? `/dang-ky?next=${encodeURIComponent(here)}` : "/dang-ky"} className="touch-target rounded-sm font-semibold text-primary-700 hover:underline">
          Đăng ký
        </Link>
      </p>
    </form>
  );
}

interface LoginDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: (me: Me) => void;
  /** true: người dùng vừa bị hết phiên giữa chừng, không phải khách mới vào. */
  expired?: boolean;
  description?: string;
}

/** Đăng nhập tại chỗ để không mất những gì đã chọn. */
export function LoginDialog({ open, onOpenChange, onSuccess, expired = false, description }: LoginDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={expired ? "Phiên đăng nhập đã hết hạn" : "Đăng nhập để tiếp tục"}
      description={description ?? (expired ? "Đăng nhập lại ngay tại đây, thông tin bạn đã nhập vẫn còn." : "Giờ khám được giữ theo tài khoản. Bạn sẽ quay lại đúng bước đang làm.")}
      data-testid="login-dialog"
    >
      <LoginForm onSuccess={onSuccess} submitLabel="Đăng nhập và tiếp tục" />
    </Dialog>
  );
}
