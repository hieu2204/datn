"use client";

import { Copy, KeyRound, Lock, LockOpen, PencilLine, Plus, Search, ShieldAlert, UserCog } from "lucide-react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog, Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { Role, Schema } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDateTime } from "@/lib/format";
import { accountStatusLabels, roleLabels } from "@/lib/labels";
import { ADMIN_KEY } from "./shared";

type Account = Schema<"AdminAccount">;
type Status = Account["status"];
type StaffRole = Exclude<Role, "patient">;
type Issued = Schema<"TemporaryPassword">;

const ACCOUNTS_KEY = [...ADMIN_KEY, "accounts"];
const roles = ["receptionist", "doctor", "admin", "patient"] as const satisfies readonly Role[];
const statuses = ["active", "pending", "disabled"] as const satisfies readonly Status[];
const statusTones: Record<Status, BadgeTone> = { active: "success", pending: "warning", disabled: "danger" };

export function Accounts() {
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const [q, setQ] = useState("");
  const [role, setRole] = useState<Role | "all">("all");
  const [status, setStatus] = useState<Status | "all">("all");
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  // Chỉ nằm trong bộ nhớ của trang này: đóng hộp là không xem lại được.
  const [issued, setIssued] = useState<Issued | null>(null);
  const query = useQuery({
    queryKey: [...ACCOUNTS_KEY, { q, role, status, page }],
    queryFn: ({ signal }) => api.get("/admin/accounts", { query: { q: q || null, role: role === "all" ? null : role, status: status === "all" ? null : status, page }, signal }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => void client.invalidateQueries({ queryKey: ACCOUNTS_KEY });
  const opened = query.data?.items.find((item) => item.id === openId) ?? null;
  const manage = (row: Account, className?: string) => (
    <Button variant="secondary" size="sm" aria-label={`Quản lý ${row.full_name}`} className={className} onClick={() => setOpenId(row.id)}>
      <PencilLine aria-hidden />
      Quản lý
    </Button>
  );

  return (
    <>
      <PageHeader title="Tài khoản" icon={UserCog} tone="teal" description="Tạo tài khoản nhân viên, cấp lại mật khẩu, khóa và mở khóa tài khoản" />
      <form
        role="search"
        className="mt-6 mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_12rem_12rem_auto_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(draft.trim());
          setPage(1);
        }}
      >
        <Input type="search" aria-label="Tìm tài khoản" icon={<Search />} placeholder="Họ tên hoặc email" value={draft} maxLength={100} onChange={(event) => setDraft(event.target.value)} />
        <Select<Role | "all">
          aria-label="Vai trò"
          value={role}
          onValueChange={(next) => {
            setRole(next);
            setPage(1);
          }}
          options={[{ value: "all", label: "Mọi vai trò" }, ...roles.map((value) => ({ value, label: roleLabels[value] }))]}
        />
        <Select<Status | "all">
          aria-label="Trạng thái"
          value={status}
          onValueChange={(next) => {
            setStatus(next);
            setPage(1);
          }}
          options={[{ value: "all", label: "Mọi trạng thái" }, ...statuses.map((value) => ({ value, label: accountStatusLabels[value] }))]}
        />
        <Button type="submit" variant="secondary" className="h-11 lg:h-11">
          Tìm
        </Button>
        <Button className="h-11 lg:h-11" onClick={() => setCreating(true)}>
          <Plus aria-hidden />
          Thêm nhân viên
        </Button>
      </form>
      {query.isLoadingError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
      ) : (
        <div className={cn("transition-opacity", query.isPlaceholderData && "opacity-60")}>
          <DataTable
            caption="Danh sách tài khoản"
            loading={query.isPending}
            rows={query.data?.items ?? []}
            rowKey={(row) => row.id}
            columns={[
              { key: "who", header: "Tài khoản", cell: (row) => <Who account={row} /> },
              {
                key: "role",
                header: "Vai trò",
                cell: (row) => (
                  <>
                    <span className="block text-ink">{roleLabels[row.role]}</span>
                    {row.doctor_name && <span className="block text-13">{row.doctor_name}</span>}
                  </>
                ),
              },
              { key: "login", header: "Đăng nhập gần nhất", nowrap: true, cell: (row) => (row.last_login_at ? <span className="tabular-nums">{formatDateTime(row.last_login_at)}</span> : "Chưa ghi nhận") },
              { key: "status", header: "Trạng thái", cell: (row) => <State account={row} /> },
              { key: "actions", header: <span className="sr-only">Thao tác</span>, align: "right", cell: (row) => manage(row) },
            ]}
            renderCard={(row) => (
              <article className="rounded-16 border border-line bg-surface p-4 text-sm shadow-xs">
                <div className="flex items-start justify-between gap-3">
                  <Who account={row} />
                  <State account={row} />
                </div>
                <div className="mt-3 flex items-center justify-between gap-3">
                  <span className="text-ink-muted">{roleLabels[row.role]}</span>
                  {manage(row, "h-11")}
                </div>
              </article>
            )}
            empty={<EmptyState icon={UserCog} title="Không có tài khoản phù hợp" description="Thử từ khóa khác hoặc bỏ bộ lọc." />}
          />
          {query.data && <Pagination className="mt-4" page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPageChange={setPage} unit="tài khoản" />}
        </div>
      )}
      <Drawer open={creating} onOpenChange={setCreating} title="Thêm nhân viên" className="w-[min(30rem,100vw)]">
        <CreateForm
          onCreated={(created) => {
            setCreating(false);
            setIssued(created);
            refresh();
          }}
        />
      </Drawer>
      <Drawer open={opened !== null} onOpenChange={(open) => !open && setOpenId(null)} title="Quản lý tài khoản" className="w-[min(30rem,100vw)]">
        {opened && <Manage key={opened.id} account={opened} onChanged={refresh} onIssued={setIssued} />}
      </Drawer>
      <PasswordDialog issued={issued} onClose={() => setIssued(null)} />
    </>
  );
}

function Who({ account }: { account: Account }) {
  return (
    <span className="block min-w-0">
      <span className="block font-medium text-ink">
        {account.full_name}
        {account.is_self && <span className="font-normal text-ink-muted"> (bạn)</span>}
      </span>
      <span className="block text-13 break-all text-ink-muted">{account.email}</span>
    </span>
  );
}

function State({ account }: { account: Account }) {
  return (
    <span className="flex flex-col items-start gap-1">
      <Badge tone={statusTones[account.status]}>{accountStatusLabels[account.status]}</Badge>
      {account.must_change_password && <span className="pl-1 text-xs text-ink-muted">Chờ đổi mật khẩu tạm</span>}
      {account.booking_locked_until && <span className="pl-1 text-xs text-warning">Tạm khóa đặt lịch</span>}
    </span>
  );
}

function CreateForm({ onCreated }: { onCreated: (created: Issued) => void }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<StaffRole>("receptionist");
  const [doctorId, setDoctorId] = useState<string | null>(null);
  const doctors = useQuery({
    queryKey: [...ADMIN_KEY, "doctor-options"],
    queryFn: ({ signal }) => api.get("/admin/doctors", { query: { page_size: 100 }, signal }),
    enabled: role === "doctor",
  });
  const mutation = useMutation({
    mutationFn: () => api.post("/admin/accounts", { body: { email: email.trim(), full_name: name.trim(), phone: phone.trim() || null, role, doctor_id: role === "doctor" ? doctorId : null } }),
    onSuccess: onCreated,
  });
  const fields = fieldErrors(mutation.error);
  const ready = email.trim() && name.trim() && (role !== "doctor" || doctorId);
  return (
    <form
      noValidate
      className="flex flex-col gap-4 p-5 sm:p-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) mutation.mutate();
      }}
    >
      <p className="text-sm text-ink-muted">Bệnh nhân tự đăng ký trên trang web. Ở đây chỉ tạo tài khoản cho nhân viên bệnh viện.</p>
      <Field label="Vai trò" required error={fields.role}>
        <Select<StaffRole> value={role} onValueChange={setRole} options={(["receptionist", "doctor", "admin"] as const).map((value) => ({ value, label: roleLabels[value] }))} />
      </Field>
      {role === "doctor" && (
        <Field label="Hồ sơ bác sĩ" required error={doctors.isError ? errorMessage(doctors.error) : fields.doctor_id} hint="Bác sĩ chỉ thấy lịch khám của hồ sơ này.">
          <Select
            value={doctorId}
            onValueChange={(id) => {
              setDoctorId(id);
              const doctor = doctors.data?.items.find((item) => item.id === id);
              if (doctor && !name.trim()) setName(doctor.display_name);
            }}
            placeholder={doctors.isPending ? "Đang tải" : "Chọn bác sĩ"}
            disabled={!doctors.data}
            options={(doctors.data?.items ?? []).map((item) => ({ value: item.id, label: `${item.display_name} · ${item.department.name}` }))}
          />
        </Field>
      )}
      <Field label="Họ và tên" required error={fields.full_name}>
        <Input value={name} maxLength={100} autoComplete="off" onChange={(event) => setName(event.target.value)} />
      </Field>
      <Field label="Email công việc" required error={fields.email} hint="Dùng để đăng nhập, không đổi được.">
        <Input type="email" value={email} maxLength={254} autoComplete="off" onChange={(event) => setEmail(event.target.value)} />
      </Field>
      <Field label="Số điện thoại" error={fields.phone} hint="Không bắt buộc">
        <Input type="tel" value={phone} maxLength={20} autoComplete="off" onChange={(event) => setPhone(event.target.value)} />
      </Field>
      {mutation.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" loading={mutation.isPending} disabled={!ready}>
        Tạo và lấy mật khẩu tạm
      </Button>
    </form>
  );
}

function Manage({ account, onChanged, onIssued }: { account: Account; onChanged: () => void; onIssued: (issued: Issued) => void }) {
  const params = { account_id: account.id };
  const isPatient = account.role === "patient";
  const [name, setName] = useState(account.full_name);
  const save = useMutation({
    mutationFn: () => api.patch("/admin/accounts/{account_id}", { params, body: { full_name: name.trim() } }),
    onSuccess: () => {
      toast.success("Đã lưu tài khoản");
      onChanged();
    },
  });
  const fields = fieldErrors(save.error);
  return (
    <div className="flex flex-col gap-6 p-5 sm:p-6">
      <div className="rounded-16 bg-hero p-4">
        <div className="flex items-start justify-between gap-3">
          <Who account={account} />
          <State account={account} />
        </div>
        <p className="mt-2 text-13 text-ink-muted">
          {roleLabels[account.role]} · {account.phone_masked ?? "Chưa có số điện thoại"}
          {isPatient && ` · ${account.upcoming_count} lịch sắp tới`}
        </p>
      </div>
      <form
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <Field label="Họ và tên" error={fields.full_name}>
          <Input value={name} maxLength={100} onChange={(event) => setName(event.target.value)} />
        </Field>
        {save.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(save.error)}</Alert>}
        <Button type="submit" variant="secondary" className="w-fit" loading={save.isPending} disabled={!name.trim() || name.trim() === account.full_name}>
          Lưu tên
        </Button>
      </form>
      {account.is_self ? (
        <Alert tone="neutral">Đây là tài khoản của bạn. Đổi mật khẩu bằng mục Đổi mật khẩu trong menu; không thể tự khóa mình.</Alert>
      ) : (
        <div className="flex flex-col gap-3 border-t border-line pt-5">
          {account.booking_locked_until && (
            <ConfirmDialog
              trigger={
                <Button variant="secondary">
                  <LockOpen aria-hidden />
                  Mở khóa đặt lịch
                </Button>
              }
              title="Cho phép đặt lịch trở lại?"
              description={`Tài khoản đang bị khóa đặt lịch tới ${formatDateTime(account.booking_locked_until)} do vắng mặt nhiều lần.`}
              confirmLabel="Mở khóa đặt lịch"
              onConfirm={async () => {
                await api.post("/admin/accounts/{account_id}/unlock-booking", { params });
                toast.success("Đã mở khóa đặt lịch");
                onChanged();
              }}
            />
          )}
          {isPatient ? (
            <p className="text-sm text-ink-muted">Bệnh nhân tự đặt lại mật khẩu bằng mã gửi qua email ở mục Quên mật khẩu.</p>
          ) : (
            <ConfirmDialog
              trigger={
                <Button variant="secondary">
                  <KeyRound aria-hidden />
                  Cấp mật khẩu tạm
                </Button>
              }
              title={`Cấp mật khẩu tạm cho ${account.full_name}?`}
              description="Mật khẩu cũ hết tác dụng ngay và mọi thiết bị của người này bị đăng xuất."
              confirmLabel="Cấp mật khẩu tạm"
              onConfirm={async () => {
                onIssued(await api.post("/admin/accounts/{account_id}/reset-password", { params }));
                onChanged();
              }}
            />
          )}
          {account.email.endsWith("@xoa.invalid") ? (
            <p className="text-sm text-ink-muted">Người này đã tự xóa tài khoản nên không mở lại được.</p>
          ) : account.status === "disabled" ? (
            <ConfirmDialog
              trigger={
                <Button>
                  <LockOpen aria-hidden />
                  Mở khóa tài khoản
                </Button>
              }
              title={`Mở khóa cho ${account.full_name}?`}
              description="Người này đăng nhập lại được bằng mật khẩu đang có."
              confirmLabel="Mở khóa tài khoản"
              onConfirm={async () => {
                await api.post("/admin/accounts/{account_id}/enable", { params });
                toast.success("Đã mở khóa tài khoản");
                onChanged();
              }}
            />
          ) : (
            <ConfirmDialog
              trigger={
                <Button variant="danger-outline">
                  <Lock aria-hidden />
                  Khóa tài khoản
                </Button>
              }
              title={`Khóa tài khoản của ${account.full_name}?`}
              description="Người này bị đăng xuất ngay và không đăng nhập được cho tới khi mở khóa."
              confirmLabel="Khóa tài khoản"
              tone="danger"
              onConfirm={async () => {
                await api.post("/admin/accounts/{account_id}/disable", { params });
                toast.success("Đã khóa tài khoản");
                onChanged();
              }}
            >
              {account.upcoming_count > 0 && <Alert tone="warning">Còn {account.upcoming_count} lịch hẹn sắp tới. Hệ thống không tự hủy, hãy nhờ lễ tân xử lý.</Alert>}
            </ConfirmDialog>
          )}
        </div>
      )}
    </div>
  );
}

/** Mật khẩu tạm chỉ hiện ở đây một lần. */
function PasswordDialog({ issued, onClose }: { issued: Issued | null; onClose: () => void }) {
  async function copy() {
    if (!issued) return;
    try {
      await navigator.clipboard.writeText(issued.temporary_password);
      toast.success("Đã chép mật khẩu tạm");
    } catch {
      toast.warning("Trình duyệt không cho chép. Hãy chọn và chép bằng tay.");
    }
  }
  return (
    <Dialog
      open={issued !== null}
      onOpenChange={(open) => !open && onClose()}
      title="Mật khẩu tạm"
      description={issued ? `Giao cho ${issued.account.full_name} (${issued.account.email}).` : undefined}
      footer={
        <>
          <Button variant="secondary" onClick={() => void copy()}>
            <Copy aria-hidden />
            Chép mật khẩu
          </Button>
          <Button onClick={onClose}>Tôi đã lưu</Button>
        </>
      }
    >
      <p data-testid="temporary-password" className="rounded-md bg-muted p-4 text-center font-mono text-xl font-semibold tracking-wide select-all">
        {issued?.temporary_password}
      </p>
      <p className="mt-3 flex items-start gap-2 text-sm text-ink-muted">
        <ShieldAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
        Mật khẩu chỉ hiện một lần. Người nhận phải đổi mật khẩu ngay khi đăng nhập.
      </p>
    </Dialog>
  );
}
