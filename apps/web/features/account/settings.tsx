"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { Bot, Download, KeyRound, Settings, Trash2, User, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api, isApiError } from "@/lib/api/client";
import type { Me } from "@/lib/api/types";
import { applyFormError } from "@/lib/errors";
import { toDateStr } from "@/lib/format";
import { useMe, useSetMe } from "@/lib/session";
import { SUPPORT_EMAIL } from "@/lib/site";
import { fullNameField, newPasswordField, normalizePhone, phoneField } from "@/features/auth/fields";
import { PasswordRules } from "@/features/auth/password-rules";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import { toast, toastError } from "@/components/ui/toast";

function SettingsCard({ icon: Icon, title, description, children }: { icon: LucideIcon; title: string; description: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={title} className="grid grid-cols-1 gap-5 rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-7 xl:grid-cols-[17rem_minmax(0,1fr)] xl:gap-10">
      <div>
        <h2 className="flex items-center gap-3 text-lg font-semibold">
          <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-md bg-primary-50 text-primary-600">
            <Icon className="size-5" />
          </span>
          {title}
        </h2>
        <p className="mt-3 text-sm text-ink-muted">{description}</p>
      </div>
      <div className="min-w-0 max-w-xl">{children}</div>
    </section>
  );
}

// API chỉ trả số đã che nên ô trống nghĩa là giữ nguyên số cũ.
const profileSchema = z.object({ full_name: fullNameField, phone: z.literal("").or(phoneField) });

function ProfileForm({ me }: { me: Me }) {
  const setMe = useSetMe();
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, setError, reset, formState } = useForm({ resolver: zodResolver(profileSchema), defaultValues: { full_name: me.full_name, phone: "" } });
  const { errors, isSubmitting, isDirty } = formState;

  async function submit({ full_name: fullName, phone }: z.infer<typeof profileSchema>) {
    setFormError(null);
    try {
      const { me: saved } = await api.patch("/me", { body: { full_name: fullName, ...(phone && { phone: normalizePhone(phone) }) } });
      setMe(saved);
      reset({ full_name: saved.full_name, phone: "" });
      toast.success("Đã lưu thông tin tài khoản");
    } catch (error) {
      setFormError(applyFormError(error, setError, ["full_name", "phone"]));
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      <Field label="Email" hint="Email dùng để đăng nhập và nhận thư, không đổi được.">
        <Input value={me.email} disabled readOnly />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Họ và tên" error={errors.full_name?.message}>
          <Input autoComplete="name" {...register("full_name")} />
        </Field>
        <Field label="Số điện thoại" error={errors.phone?.message} hint={me.phone_masked ? `Đang lưu ${me.phone_masked}. Để trống nếu không đổi.` : "Chưa có số điện thoại."}>
          <Input type="tel" inputMode="tel" autoComplete="tel" placeholder="0901234567" {...register("phone")} />
        </Field>
      </div>
      <Button type="submit" loading={isSubmitting} disabled={!isDirty} className="w-fit">
        Lưu thay đổi
      </Button>
    </form>
  );
}

const passwordSchema = z
  .object({ current_password: z.string().min(1, "Hãy nhập mật khẩu hiện tại"), new_password: newPasswordField, confirm: z.string() })
  .refine((values) => values.new_password === values.confirm, { path: ["confirm"], message: "Hai mật khẩu chưa giống nhau" });
const emptyPasswords = { current_password: "", new_password: "", confirm: "" };

function PasswordForm({ me }: { me: Me }) {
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
    } catch (error) {
      if (isApiError(error, "INVALID_CREDENTIALS")) setError("current_password", { message: "Mật khẩu hiện tại không đúng" }, { shouldFocus: true });
      else setFormError(applyFormError(error, setError, ["current_password", "new_password"]));
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit(submit)} className="flex flex-col gap-4">
      {formError && <Alert tone="danger">{formError}</Alert>}
      {me.google_linked && (
        <Alert tone="neutral">
          Bạn đăng nhập được bằng Google. Nếu tài khoản chưa từng có mật khẩu,{" "}
          <Link href="/quen-mat-khau" className="font-semibold text-primary-700 underline-offset-4 hover:underline">
            đặt mật khẩu qua email
          </Link>
          .
        </Alert>
      )}
      <Field label="Mật khẩu hiện tại" error={errors.current_password?.message}>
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

function AiConsent({ me }: { me: Me }) {
  const setMe = useSetMe();
  const consent = useMutation({
    mutationFn: (accepted: boolean) => api.post("/me/ai-consent", { body: { accepted } }),
    onSuccess: ({ me: saved }) => {
      setMe(saved);
      toast.success(saved.ai_consent ? "Đã cho phép dùng Claude" : "Đã rút lại đồng ý", {
        description: saved.ai_consent ? undefined : "Trợ lý trả lời ở chế độ cơ bản, không gửi nội dung ra ngoài.",
      });
    },
    onError: toastError,
  });
  return (
    <div className="flex flex-col gap-4">
      <Switch
        label="Cho phép gửi nội dung trò chuyện tới Anthropic"
        description="Trước khi gửi, hệ thống che số điện thoại, số căn cước, mã thẻ BHYT và email. Bên nhận lưu 30 ngày với mô hình mặc định."
        checked={consent.isPending ? consent.variables : me.ai_consent}
        disabled={consent.isPending}
        onCheckedChange={(accepted) => consent.mutate(accepted)}
      />
      <p className="text-sm text-ink-muted">
        Tắt đi vẫn hỏi được, trợ lý sẽ trả lời ở chế độ cơ bản ngay trên máy chủ của hệ thống. Xem{" "}
        <Link href="/bao-mat#tro-ly-ai" className="font-medium text-primary-700 underline underline-offset-4">
          Chính sách bảo mật
        </Link>
        .
      </p>
    </div>
  );
}

/** Tải bằng fetch thay vì liên kết thẳng, để hết phiên hay lỗi thì báo tại chỗ chứ không mở ra trang JSON lỗi. */
function ExportData() {
  const download = useMutation({
    mutationFn: () => api.get("/me/export"),
    onSuccess: (data) => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = `an-tam-du-lieu-${toDateStr(Date.now())}.json`;
      link.click();
      URL.revokeObjectURL(url);
      toast.success("Đã tải bản sao dữ liệu");
    },
    onError: toastError,
  });
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm">Tệp JSON gồm tài khoản, hồ sơ người khám, lịch hẹn, đánh giá và cuộc trò chuyện với trợ lý. Tệp chứa thông tin sức khỏe, hãy cất giữ cẩn thận.</p>
      <Button variant="secondary" loading={download.isPending} className="w-fit" onClick={() => download.mutate()}>
        {!download.isPending && <Download aria-hidden />}
        Tải dữ liệu của tôi
      </Button>
      <p className="flex items-start gap-2.5 border-t border-line pt-4 text-sm text-ink-muted">
        <Trash2 aria-hidden className="mt-0.5 size-4 shrink-0" />
        <span>
          Muốn xóa tài khoản và dữ liệu, gửi yêu cầu tới{" "}
          <a href={`mailto:${SUPPORT_EMAIL}`} className="font-medium text-primary-700 underline underline-offset-4">
            {SUPPORT_EMAIL}
          </a>{" "}
          từ email đã đăng ký.
        </span>
      </p>
    </div>
  );
}

export function AccountSettings() {
  const { me } = useMe();
  if (!me) return null;
  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Cài đặt tài khoản" icon={Settings} />
      <SettingsCard icon={User} title="Thông tin tài khoản" description="Tên này dùng khi hệ thống gửi thư và gọi bạn ở quầy tiếp đón.">
        <ProfileForm me={me} />
      </SettingsCard>
      <SettingsCard icon={KeyRound} title="Mật khẩu" description="Đổi mật khẩu sẽ đăng xuất mọi thiết bị khác, trừ thiết bị này.">
        <PasswordForm me={me} />
      </SettingsCard>
      <SettingsCard icon={Bot} title="Trợ lý AI" description="Bạn quyết định nội dung trò chuyện có được gửi cho mô hình Claude hay không.">
        <AiConsent me={me} />
      </SettingsCard>
      <SettingsCard icon={Download} title="Dữ liệu của bạn" description="Tải bản sao dữ liệu hệ thống đang lưu về bạn.">
        <ExportData />
      </SettingsCard>
    </div>
  );
}
