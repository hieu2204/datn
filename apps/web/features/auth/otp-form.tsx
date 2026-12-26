"use client";

import { ExternalLink, Mail } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { api, isApiError } from "@/lib/api/client";
import { errorMessage } from "@/lib/errors";
import { formatCountdown } from "@/lib/format";
import { useSetMe } from "@/lib/session";
import type { OtpPurpose } from "@/lib/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { OtpInput } from "@/components/ui/otp-input";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { clearOtpRequest, purposeSlugs, saveOtpRequest, saveResetToken, useOtpRequest, useClearWhenDone, useSecondsLeft, type OtpRequest } from "./otp-request";
import { useLeaveWhenSignedIn } from "./use-after-login";

const CODE_LENGTH = 6;
const startPaths: Record<OtpPurpose, string> = { register: "/dang-ky", login: "/dang-nhap", reset: "/quen-mat-khau" };

function CodeForm({ request, next }: { request: OtpRequest; next: string | null }) {
  const { email, purpose, remember } = request;
  const router = useRouter();
  const setMe = useSetMe();
  const leaving = useLeaveWhenSignedIn(next);
  const markDone = useClearWhenDone(clearOtpRequest);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState<"verify" | "resend" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const resendIn = useSecondsLeft(request.resendAt);
  const expiresIn = useSecondsLeft(request.expiresAt);
  const locked = isApiError(error, "OTP_LOCKED");

  async function verify(value: string) {
    if (busy) return;
    setBusy("verify");
    setError(null);
    try {
      const { me, reset_token: resetToken } = await api.post("/auth/verify-otp", { body: { email, purpose, code: value, remember } });
      markDone();
      if (resetToken) {
        saveResetToken(resetToken);
        router.replace("/dat-lai-mat-khau");
      } else if (me) {
        if (purpose === "register") toast.success("Tài khoản đã sẵn sàng", { description: `Chào mừng ${me.full_name} đến với An Tâm.` });
        setMe(me);
      }
    } catch (cause) {
      setError(cause);
      setCode("");
      setBusy(null);
    }
  }

  async function resend() {
    setBusy("resend");
    setError(null);
    try {
      saveOtpRequest(await api.post("/auth/send-otp", { body: { email, purpose } }), purpose, remember);
      setCode("");
      toast.success("Đã gửi mã mới");
    } catch (cause) {
      setError(cause);
    } finally {
      setBusy(null);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (code.length === CODE_LENGTH) void verify(code);
  }

  const verifying = busy === "verify" || leaving;
  return (
    <form noValidate onSubmit={submit} className="flex flex-col gap-5">
      <p className="flex items-center gap-3.5 rounded-md bg-primary-50 p-4 text-sm">
        <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-md bg-surface text-primary-600 shadow-xs">
          <Mail className="size-5" />
        </span>
        <span className="min-w-0">
          Nếu email hợp lệ, mã {CODE_LENGTH} số đã được gửi tới <strong className="font-semibold wrap-break-word">{email}</strong>
        </span>
      </p>
      <Field
        label="Mã xác thực"
        error={error ? errorMessage(error) : null}
        hint={expiresIn > 0 ? `Mã còn hiệu lực ${formatCountdown(expiresIn * 1000)}` : "Mã đã hết hạn. Hãy bấm gửi lại mã."}
      >
        <OtpInput autoFocus value={code} onChange={setCode} onComplete={(value) => void verify(value)} disabled={verifying || locked} className="max-w-none" />
      </Field>
      <Button type="submit" size="lg" fullWidth loading={verifying} disabled={code.length < CODE_LENGTH || locked}>
        Xác nhận
      </Button>
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <Button variant="link" className="touch-target" loading={busy === "resend"} disabled={resendIn > 0 || verifying || locked} onClick={() => void resend()}>
          {resendIn > 0 ? `Gửi lại mã sau ${resendIn} giây` : "Gửi lại mã"}
        </Button>
        <Link href={startPaths[purpose]} onClick={clearOtpRequest} className="touch-target rounded-sm font-medium text-ink-muted hover:text-primary-700 hover:underline">
          Dùng email khác
        </Link>
      </div>
      <p className="text-sm text-ink-muted">
        Chưa thấy mã? Hãy xem cả mục Thư rác.
        {purpose === "register" && (
          <>
            {" "}
            Email đã có tài khoản thì không nhận mã mới, hãy{" "}
            <Link href="/dang-nhap" onClick={clearOtpRequest} className="font-semibold text-primary-700 underline-offset-4 hover:underline">
              đăng nhập
            </Link>
            .
          </>
        )}
      </p>
      <Alert tone="neutral">
        Đang dùng bản demo mà chưa thấy thư?{" "}
        <a href="/hop-thu-demo" target="_blank" rel="noopener" className="font-semibold text-primary-700 underline-offset-4 hover:underline">
          Mở hộp thư demo để lấy mã
          <ExternalLink aria-label="(mở tab mới)" className="ml-1 inline size-3.5" />
        </a>
      </Alert>
    </form>
  );
}

export function OtpForm({ purposeSlug, next }: { purposeSlug: string | null; next: string | null }) {
  const request = useOtpRequest();
  if (request === undefined) {
    return (
      <LoadingRegion className="flex flex-col gap-5">
        <Skeleton className="h-18 rounded-md" />
        <Skeleton className="h-14 rounded-md" />
        <Skeleton className="h-12 rounded-md" />
      </LoadingRegion>
    );
  }
  if (request === null || purposeSlugs[request.purpose] !== purposeSlug) {
    return (
      <EmptyState
        icon={Mail}
        className="px-0 py-4"
        title="Chưa có mã nào đang chờ"
        description="Trang này chỉ mở được trong tab vừa yêu cầu mã. Hãy nhập lại email để nhận mã mới."
        action={
          <Button asChild>
            <Link href={purposeSlug === "dang-ky" ? "/dang-ky" : purposeSlug === "dat-lai-mat-khau" ? "/quen-mat-khau" : "/dang-nhap"}>Yêu cầu mã mới</Link>
          </Button>
        }
      />
    );
  }
  return <CodeForm request={request} next={next} />;
}
