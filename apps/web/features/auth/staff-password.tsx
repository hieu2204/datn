"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRequireRole, useSetMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { LoadingRegion, SkeletonText } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { ChangePasswordForm } from "./change-password-form";

/** Nhân viên đổi mật khẩu; người đang dùng mật khẩu tạm bị đưa tới đây trước khi làm việc khác. */
export function StaffPassword() {
  const router = useRouter();
  const setMe = useSetMe();
  const { me, allowed, isError, error, refetch } = useRequireRole("receptionist", "doctor", "admin");
  if (isError) return <ErrorState error={error} onRetry={() => void refetch()} />;
  if (!me) {
    return (
      <LoadingRegion>
        <SkeletonText lines={4} />
      </LoadingRegion>
    );
  }
  if (!allowed) {
    return (
      <Button asChild fullWidth>
        <Link href="/tai-khoan/cai-dat">Đổi mật khẩu trong Cài đặt tài khoản</Link>
      </Button>
    );
  }
  return (
    <div className="flex flex-col gap-4">
      {me.must_change_password && (
        <Alert tone="warning" title="Bạn đang dùng mật khẩu tạm">
          Hãy đặt mật khẩu của riêng bạn để bắt đầu làm việc.
        </Alert>
      )}
      <ChangePasswordForm
        currentLabel={me.must_change_password ? "Mật khẩu tạm được cấp" : "Mật khẩu hiện tại"}
        onChanged={() => {
          setMe({ ...me, must_change_password: false });
          router.replace(me.home_path);
        }}
      />
      {!me.must_change_password && (
        <Button asChild variant="ghost">
          <Link href={me.home_path}>Quay lại trang làm việc</Link>
        </Button>
      )}
    </div>
  );
}
