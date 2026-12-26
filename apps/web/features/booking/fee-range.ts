import { formatMoney } from "@/lib/format";

/** "Phí khám từ 300.000đ đến 400.000đ, tùy bác sĩ"; null khi khoa chưa có bác sĩ. */
export function feeRangeText(doctors: readonly { fee: number }[]): string | null {
  if (doctors.length === 0) return null;
  const fees = doctors.map(({ fee }) => fee);
  const [low, high] = [Math.min(...fees), Math.max(...fees)];
  return low === high ? `Phí khám ${formatMoney(low)}` : `Phí khám từ ${formatMoney(low)} đến ${formatMoney(high)}, tùy bác sĩ`;
}
