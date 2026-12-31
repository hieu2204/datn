import type { BhytCoverage, Schema } from "@/lib/api/types";
import { formatMoney } from "@/lib/format";
import { bhytCoverageLabels } from "@/lib/labels";
import { settingLabels } from "./settings";

export interface AuditChange {
  label: string;
  /** null khi mục này mới được thêm hoặc vừa bị xóa: chỉ có một giá trị. */
  before: string | null;
  after: string;
}

const fieldLabels: Partial<Record<string, string>> = {
  ...settingLabels,
  fee: "Phí khám",
  accepts_bhyt: "Nhận BHYT",
  active: "Đang nhận khám",
  name: "Tên",
  group_name: "Nhóm",
  price: "Giá",
  price_from: "Giá từ",
  note: "Ghi chú",
  bhyt: "BHYT",
  title: "Học vị",
  department_id: "Chuyên khoa",
  position: "Chức vụ",
  focus: "Chuyên sâu",
  room: "Phòng khám",
  amount: "Số tiền",
  reason: "Lý do",
};
const moneyFields = new Set(["fee", "price", "amount"]);

function valueText(field: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "trống";
  if (typeof value === "boolean") return value ? "Có" : "Không";
  if (typeof value === "number" && moneyFields.has(field)) return formatMoney(value);
  if (field === "bhyt" && typeof value === "string") return bhytCoverageLabels[value as BhytCoverage] ?? value;
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);

/** Đọc `detail` dạng {trường: {old, new}} của một dòng nhật ký; dòng không kèm thay đổi thì trả mảng rỗng. */
export function auditChanges(item: Schema<"AuditItem">): AuditChange[] {
  const detail: unknown = "detail" in item ? item.detail : null;
  if (!isObject(detail)) return [];
  const created = item.action.endsWith(".create");
  const deleted = item.action.endsWith(".delete");
  return Object.entries(detail).flatMap(([field, change]) => {
    // Hủy phiếu, gỡ vắng mặt… ghi giá trị phẳng, không phải cặp cũ/mới.
    if (field === "amount" || field === "reason") return [{ label: fieldLabels[field] ?? field, before: null, after: valueText(field, change) }];
    if (!isObject(change) || !("new" in change)) return [];
    const [before, after] = [valueText(field, change.old), valueText(field, change.new)];
    const label = fieldLabels[field] ?? field;
    // Thêm mới hay xóa thì một đầu luôn trống, ghi "trống → …" chỉ làm rối.
    return [created || deleted ? { label, before: null, after: deleted ? before : after } : { label, before, after }];
  });
}
