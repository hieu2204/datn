"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Mail } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput } from "@/components/ui/input";
import type { Role } from "@/lib/api/types";
import { ME_KEY } from "@/lib/session";
import { sampleMe } from "../../samples";

/** Bộ nhớ truy vấn riêng để tài khoản mẫu không lẫn sang phiên thật. */
export function PreviewSession({ role, children }: { role: Role; children: ReactNode }) {
  const [client] = useState(() => {
    const preview = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } });
    preview.setQueryData(ME_KEY, { me: sampleMe(role), server_now: new Date().toISOString() });
    return preview;
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

export function LoginPreview() {
  return (
    <form className="flex flex-col gap-5" onSubmit={(event) => event.preventDefault()}>
      <Field label="Email">
        <Input type="email" icon={<Mail />} autoComplete="email" defaultValue="an.nguyen@example.com" />
      </Field>
      <Field label="Mật khẩu">
        <PasswordInput />
      </Field>
      <div className="flex items-center justify-between gap-3">
        <Checkbox label="Ghi nhớ đăng nhập" defaultChecked />
        <Button asChild variant="link">
          <Link href="/ui">Quên mật khẩu?</Link>
        </Button>
      </div>
      <Button type="submit" size="lg" fullWidth>
        Đăng nhập
      </Button>
      <Button variant="secondary" fullWidth className="h-12">
        <Mail aria-hidden />
        Đăng nhập bằng mã gửi qua email
      </Button>
      <Alert tone="neutral">Nhân viên bệnh viện đăng nhập tại cùng trang này; hệ thống tự chuyển đến trang làm việc theo vai trò.</Alert>
    </form>
  );
}
