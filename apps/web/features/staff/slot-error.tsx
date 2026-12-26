import { SlotChips } from "@/components/domain/slot-grid";
import { Alert } from "@/components/ui/alert";
import { isApiError } from "@/lib/api/error";
import type { SlotRef } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { formatDayMonth, toDateStr } from "@/lib/format";

/** Lỗi đặt hoặc đổi giờ, kèm giờ gần nhất còn trống khi giờ vừa chọn đã có người lấy. */
export function SlotError({ error, onPick }: { error: unknown; onPick: (slot: SlotRef) => void }) {
  const raw = isApiError(error, "SLOT_TAKEN") ? error.details.suggestions : null;
  const suggestions = Array.isArray(raw) ? (raw as SlotRef[]) : [];
  const dates = [...new Set(suggestions.map((slot) => toDateStr(slot.starts_at)))];
  return (
    <Alert tone="danger">
      <p>{errorMessage(error)}</p>
      {suggestions.length > 0 && <p className="mt-2 font-medium">Giờ gần nhất còn trống</p>}
      {/* Gợi ý có thể rơi sang ngày khác nên phải ghi rõ ngày. */}
      {dates.map((date) => (
        <div key={date} className="mt-2">
          <p className="mb-1.5 text-13 text-ink-muted">Ngày {formatDayMonth(date)}</p>
          <SlotChips slots={suggestions.filter((slot) => toDateStr(slot.starts_at) === date)} onSelect={onPick} />
        </div>
      ))}
    </Alert>
  );
}
