"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { Bot, Download, KeyRound, Settings, Trash2, User, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { Me } from "@/lib/api/types";
import { applyFormError, fieldErrors } from "@/lib/errors";
import { toDateStr } from "@/lib/format";
import { useMe, useSetMe } from "@/lib/session";
import { SUPPORT_EMAIL } from "@/lib/site";
import { ChangePasswordForm } from "@/features/auth/change-password-form";
import { fullNameField, normalizePhone, phoneField } from "@/features/auth/fields";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/choice";
import { ConfirmDialog } from "@/components/ui/dialog";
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

function PasswordForm({ me }: { me: Me }) {
  return (
    <div className="flex flex-col gap-4">
      {me.google_linked && (
        <Alert tone="neutral">
          Bạn đăng nhập được bằng Google. Nếu tài khoản chưa từng có mật khẩu,{" "}
          <Link href="/quen-mat-khau" className="font-semibold text-primary-700 underline-offset-4 hover:underline">
            đặt mật khẩu qua email
          </Link>
          .
        </Alert>
      )}
      <ChangePasswordForm />
    </div>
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
      <p className="border-t border-line pt-4 text-sm text-ink-muted">
        Muốn rút lại đồng ý xử lý dữ liệu sức khỏe mà vẫn giữ tài khoản, gửi yêu cầu tới{" "}
        <a href={`mailto:${SUPPORT_EMAIL}`} className="font-medium text-primary-700 underline underline-offset-4">
          {SUPPORT_EMAIL}
        </a>{" "}
        từ email đã đăng ký.
      </p>
      <DeleteAccount />
    </div>
  );
}

function DeleteAccount() {
  const [password, setPassword] = useState("");
  // Lý do bị từ chối (ví dụ còn lịch chưa khám) hiện ngay dưới ô mật khẩu.
  const [reason, setReason] = useState<string | null>(null);
  return (
    <ConfirmDialog
      trigger={
        <Button variant="danger-outline" className="w-fit" data-testid="delete-account">
          <Trash2 aria-hidden />
          Xóa tài khoản
        </Button>
      }
      title="Xóa tài khoản vĩnh viễn?"
      description="Tên, số điện thoại, hồ sơ người khám, cuộc trò chuyện và nội dung đánh giá sẽ bị xóa. Lịch đã khám được giữ lại dưới dạng ẩn danh. Không khôi phục được."
      confirmLabel="Xóa tài khoản"
      cancelLabel="Giữ lại"
      tone="danger"
      confirmDisabled={!password}
      onOpenChange={(open) => {
        if (open) return;
        setPassword("");
        setReason(null);
      }}
      onConfirm={async () => {
        setReason(null);
        try {
          await api.post("/me/delete", { body: { password } });
        } catch (error) {
          setReason(fieldErrors(error).password ?? null);
          throw error;
        }
        // Tải lại cả trang để không còn dữ liệu cũ nào trong bộ nhớ.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/");
      }}
    >
      <Field label="Mật khẩu" required error={reason} hint="Đăng ký bằng Google hoặc mã email mà chưa đặt mật khẩu thì dùng “Quên mật khẩu” trước.">
        <PasswordInput autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
      </Field>
    </ConfirmDialog>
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
