"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Phone, User } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { api, isApiError } from "@/lib/api/client";
import type { GoogleState } from "@/lib/api/types";
import { applyFormError } from "@/lib/errors";
import { useSetMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { EmptyState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { consentFields, HealthConsent, TermsConsent } from "./consent-field";
import { fullNameField, normalizePhone, phoneField } from "./fields";
import { useLeaveWhenSignedIn } from "./use-after-login";

const schema = z.object({
  full_name: fullNameField,
  phone: phoneField,
  ...consentFields,
});
type Values = z.infer<typeof schema>;

const loginPath = (next: string | null) => (next ? `/dang-nhap?next=${encodeURIComponent(next)}` : "/dang-nhap");

/** Bước cuối của người lần đầu vào bằng Google: Google đã xác nhận email, còn thiếu số điện thoại và đồng ý điều khoản. */
export function GoogleSignupForm({ signup, next }: { signup: GoogleState["signup"]; next: string | null }) {
  const setMe = useSetMe();
  const leaving = useLeaveWhenSignedIn(next);
  const [formError, setFormError] = useState<string | null>(null);
  const [expired, setExpired] = useState(false);
  const { register, control, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { full_name: signup?.full_name ?? "", phone: "", consent: false, health_consent: false },
  });
  const { errors, isSubmitting } = formState;

  async function submit({ full_name, phone }: Values) {
    setFormError(null);
    try {
      const { me } = await api.post("/auth/google/complete", { body: { full_name, phone: normalizePhone(phone), consent: true, health_consent: true } });
      toast.success("Tài khoản đã sẵn sàng", { description: `Chào mừng ${me.full_name} đến với An Tâm.` });
      setMe(me);
    } catch (error) {
      if (isApiError(error, "GOOGLE_EXPIRED")) setExpired(true);
      else setFormError(applyFormError(error, setError, ["full_name", "phone", "consent", "health_consent"]));
    }
  }

  if (!signup || expired) {
    return (
      <EmptyState
        icon={User}
        className="px-0 py-4"
        title="Lượt đăng nhập bằng Google đã hết hạn"
        description="Vui lòng chọn lại tài khoản Google để tiếp tục."
        action={
          <Button asChild>
            <Link href={loginPath(next)}>Về trang đăng nhập</Link>
          </Button>
        }
      />
    );
  }
  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      <p className="flex items-center gap-3.5 rounded-md bg-primary-50 p-4 text-sm">
        <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-md bg-surface shadow-xs">
          <Image src="/images/google.svg" alt="" width={20} height={20} unoptimized />
        </span>
        <span className="min-w-0">
          Google đã xác nhận email <strong className="font-semibold wrap-break-word">{signup.email}</strong>
        </span>
      </p>
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Họ và tên" required error={errors.full_name?.message}>
        <Input autoComplete="name" placeholder="Nguyễn Văn An" icon={<User />} {...register("full_name")} />
      </Field>
      <Field label="Số điện thoại" required error={errors.phone?.message}>
        <Input type="tel" inputMode="tel" autoComplete="tel" placeholder="0901234567" icon={<Phone />} {...register("phone")} />
      </Field>
      <div className="flex flex-col gap-2">
        <Controller control={control} name="consent" render={({ field }) => <TermsConsent checked={field.value} onChange={field.onChange} error={errors.consent?.message} />} />
        <Controller control={control} name="health_consent" render={({ field }) => <HealthConsent checked={field.value} onChange={field.onChange} error={errors.health_consent?.message} />} />
      </div>
      <Button type="submit" size="lg" fullWidth loading={isSubmitting || leaving}>
        Tạo tài khoản
      </Button>
      <Link href={loginPath(next)} className="touch-target w-fit rounded-sm text-sm font-medium text-ink-muted hover:text-primary-700 hover:underline">
        Dùng cách đăng nhập khác
      </Link>
    </form>
  );
}
