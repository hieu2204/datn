"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Cake, Pencil, Phone, Plus, Shield, Trash2, Users, VenusAndMars } from "lucide-react";
import { useState } from "react";
import { api, isApiError } from "@/lib/api/client";
import type { Patient } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { genderLabels, relationLabels } from "@/lib/labels";
import { useMe } from "@/lib/session";
import { PatientDialog } from "@/features/booking/patient-form";
import { PATIENTS_KEY, usePatients } from "@/features/booking/queries";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { InfoList } from "@/components/ui/info-list";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";

function ProfileCard({ patient, onEdit }: { patient: Patient; onEdit: () => void }) {
  const client = useQueryClient();

  async function remove() {
    try {
      await api.del("/patients/{patient_id}", { params: { patient_id: patient.id } });
    } catch (error) {
      if (isApiError(error, "NOT_FOUND")) void client.invalidateQueries({ queryKey: PATIENTS_KEY });
      throw error;
    }
    toast.success(`Đã xóa hồ sơ ${patient.full_name}`);
    void client.invalidateQueries({ queryKey: PATIENTS_KEY });
  }

  return (
    <article className="flex h-full flex-col rounded-lg border border-line bg-surface p-5 shadow-xs transition-[border-color,box-shadow] duration-(--duration-card) ease-out hover:border-primary-200 hover:shadow-md lg:p-6">
      <div className="flex items-center gap-4">
        <Avatar name={patient.full_name} size="md" tone="primary" className="size-14 text-lg" />
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-lg font-semibold">{patient.full_name}</h2>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-13 text-ink-muted">
            <Badge tone={patient.relation === "self" ? "primary" : "neutral"}>{relationLabels[patient.relation]}</Badge>
            {patient.age} tuổi
          </p>
        </div>
      </div>
      <InfoList
        className="my-5 border-t border-line pt-5"
        items={[
          { icon: Cake, label: "Ngày sinh", value: formatDate(patient.dob) },
          { icon: VenusAndMars, label: "Giới tính", value: genderLabels[patient.gender] },
          { icon: Phone, label: "Điện thoại", value: patient.phone_masked ?? "Chưa có" },
          { icon: Shield, label: "Thẻ BHYT", value: patient.bhyt_masked ?? "Chưa có" },
        ]}
      />
      <div className="mt-auto flex items-center gap-2">
        <Button variant="secondary" className="flex-1" onClick={onEdit}>
          <Pencil aria-hidden />
          Sửa
        </Button>
        {patient.relation !== "self" && (
          <ConfirmDialog
            trigger={
              <Button variant="ghost" size="icon" aria-label={`Xóa hồ sơ ${patient.full_name}`} className="text-danger hover:bg-danger-bg">
                <Trash2 aria-hidden />
              </Button>
            }
            title={`Xóa hồ sơ ${patient.full_name}?`}
            description={
              patient.upcoming_count > 0
                ? `Hồ sơ còn ${patient.upcoming_count} lịch sắp tới. Hãy hủy các lịch đó trước khi xóa.`
                : "Bạn sẽ không đặt lịch bằng hồ sơ này được nữa. Lịch sử khám cũ vẫn được giữ."
            }
            confirmLabel="Xóa hồ sơ"
            tone="danger"
            onConfirm={remove}
          />
        )}
      </div>
    </article>
  );
}

export function Profiles() {
  const { me } = useMe();
  const { data, error, isPending, isLoadingError, isFetching, refetch } = usePatients();
  const [editing, setEditing] = useState<Patient | "new" | null>(null);
  const full = data !== undefined && data.items.length >= data.limit;
  return (
    <div>
      <PageHeader
        title="Hồ sơ người khám"
        icon={Users}
        description={data ? `Đã dùng ${data.items.length}/${data.limit} hồ sơ. Mỗi hồ sơ là một người bạn đặt lịch cho.` : "Mỗi hồ sơ là một người bạn đặt lịch cho."}
        actions={
          <Button disabled={!data || full} onClick={() => setEditing("new")}>
            <Plus aria-hidden />
            Thêm hồ sơ
          </Button>
        }
      />
      {full && (
        <Alert tone="info" className="mt-5">
          Bạn đã lưu đủ {data.limit} hồ sơ. Xóa một hồ sơ không còn dùng để thêm người mới.
        </Alert>
      )}
      <div className="mt-6">
        {isPending && (
          <LoadingRegion label="Đang tải hồ sơ" className="grid grid-cols-1 gap-5 md:grid-cols-2">
            {[0, 1].map((item) => (
              <Skeleton key={item} className="h-76 rounded-lg" />
            ))}
          </LoadingRegion>
        )}
        {isLoadingError && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="rounded-lg border border-line bg-surface" />}
        {data?.items.length === 0 && (
          <EmptyState
            icon={Users}
            className="rounded-lg border border-line bg-surface shadow-xs"
            title="Chưa có hồ sơ nào"
            description="Thêm hồ sơ của bạn hoặc người thân để đặt lịch nhanh hơn."
            action={<Button onClick={() => setEditing("new")}>Thêm hồ sơ của tôi</Button>}
          />
        )}
        {data && data.items.length > 0 && (
          <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
            {data.items.map((patient) => (
              <li key={patient.id}>
                <ProfileCard patient={patient} onEdit={() => setEditing(patient)} />
              </li>
            ))}
          </ul>
        )}
      </div>
      <PatientDialog
        key={editing === null || editing === "new" ? "new" : editing.id}
        open={editing !== null}
        onOpenChange={(open) => {
          if (!open) setEditing(null);
        }}
        patient={editing === null || editing === "new" ? undefined : editing}
        hasSelf={data?.items.some(({ relation }) => relation === "self") ?? false}
        defaultName={me?.full_name}
        onSaved={(patient) => toast.success(`Đã lưu hồ sơ ${patient.full_name}`)}
      />
    </div>
  );
}
