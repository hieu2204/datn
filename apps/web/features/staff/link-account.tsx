"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link2, Unlink } from "lucide-react";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { StaffPatient } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { STAFF_KEY } from "./queries";

type Patient = Pick<StaffPatient, "id" | "full_name">;

/** Gửi yêu cầu nối hồ sơ lập tại quầy vào tài khoản web; quản trị viên duyệt mới gắn lịch. */
export function LinkAccount({ patient }: { patient: Patient }) {
  const client = useQueryClient();
  const [email, setEmail] = useState("");
  const lookup = useMutation({ mutationFn: (value: string) => api.post("/staff/accounts/lookup", { body: { email: value } }) });
  const holder = lookup.data;
  return (
    <ConfirmDialog
      trigger={
        <Button variant="secondary" data-testid="link-account">
          <Link2 aria-hidden />
          Xin nối tài khoản web
        </Button>
      }
      title="Gửi yêu cầu nối hồ sơ?"
      description={`Quản trị viên duyệt xong, chủ tài khoản sẽ thấy mọi lịch khám và kết quả của ${patient.full_name}. Chỉ gửi khi đã kiểm tra giấy tờ.`}
      confirmLabel="Đã kiểm tra, gửi yêu cầu"
      confirmDisabled={!holder}
      onConfirm={async () => {
        await api.post("/staff/patients/{patient_id}/link", { params: { patient_id: patient.id }, body: { email: email.trim() } });
        await client.invalidateQueries({ queryKey: STAFF_KEY });
        toast.success("Đã gửi yêu cầu, chờ quản trị viên duyệt");
      }}
    >
      <Field label="Email tài khoản của người bệnh" required>
        <Input
          type="email"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value);
            lookup.reset();
          }}
        />
      </Field>
      <Button variant="secondary" className="mt-3" loading={lookup.isPending} disabled={!email.includes("@")} onClick={() => lookup.mutate(email.trim())}>
        Tìm tài khoản
      </Button>
      {holder && (
        <Alert tone="warning" className="mt-3">
          Chủ tài khoản: <strong>{holder.full_name}</strong>. Đối chiếu đúng người rồi mới gửi.
        </Alert>
      )}
      {lookup.isError && (
        <Alert tone="danger" className="mt-3">
          {errorMessage(lookup.error)}
        </Alert>
      )}
    </ConfirmDialog>
  );
}

export function UnlinkAccount({ patient }: { patient: Patient }) {
  const client = useQueryClient();
  return (
    <ConfirmDialog
      trigger={
        <Button variant="secondary" data-testid="unlink-account">
          <Unlink aria-hidden />
          Gỡ khỏi tài khoản
        </Button>
      }
      title="Gỡ hồ sơ khỏi tài khoản?"
      description={`Tài khoản đó sẽ không còn thấy lịch khám, kết quả và phiếu thu của ${patient.full_name}.`}
      confirmLabel="Gỡ hồ sơ"
      onConfirm={async () => {
        await api.del("/staff/patients/{patient_id}/link", { params: { patient_id: patient.id } });
        await client.invalidateQueries({ queryKey: STAFF_KEY });
        toast.success("Đã gỡ hồ sơ khỏi tài khoản");
      }}
    />
  );
}
