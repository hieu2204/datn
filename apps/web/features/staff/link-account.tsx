"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Link2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { StaffPatient } from "@/lib/api/types";
import { STAFF_KEY } from "./queries";

/** Gắn hồ sơ lập tại quầy vào tài khoản web, sau khi lễ tân đã xem giấy tờ. */
export function LinkAccount({ patient }: { patient: Pick<StaffPatient, "id" | "full_name"> }) {
  const client = useQueryClient();
  const [email, setEmail] = useState("");
  return (
    <ConfirmDialog
      trigger={
        <Button variant="secondary" data-testid="link-account">
          <Link2 aria-hidden />
          Nối vào tài khoản web
        </Button>
      }
      title="Nối hồ sơ vào tài khoản?"
      description={`Chủ tài khoản sẽ thấy mọi lịch khám của ${patient.full_name}. Chỉ làm khi đã kiểm tra giấy tờ.`}
      confirmLabel="Đã kiểm tra, nối hồ sơ"
      confirmDisabled={!email.includes("@")}
      onConfirm={async () => {
        await api.post("/staff/patients/{patient_id}/link", { params: { patient_id: patient.id }, body: { email: email.trim() } });
        await client.invalidateQueries({ queryKey: STAFF_KEY });
        toast.success("Đã nối hồ sơ vào tài khoản");
      }}
    >
      <Field label="Email tài khoản của người bệnh" required>
        <Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
      </Field>
    </ConfirmDialog>
  );
}
