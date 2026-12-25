import { Star } from "lucide-react";
import type { ReactNode } from "react";
import { AuthShell } from "@/components/layout/auth-shell";
import { serverApi } from "@/lib/api/server";
import { formatDecimal, formatNumber } from "@/lib/format";

const HIGHLIGHT_TIMEOUT_MS = 1_500;

/** Dòng số liệu chỉ để trang trí: API chậm hay lỗi thì bỏ qua, không cản việc đăng nhập. */
async function hospitalHighlight(): Promise<ReactNode> {
  const stats = await serverApi.get("/hospital", { signal: AbortSignal.timeout(HIGHLIGHT_TIMEOUT_MS) }).then(
    (hospital) => hospital.stats,
    () => null,
  );
  return (
    stats && (
      <>
        <Star aria-hidden className="mr-1.5 inline size-4 -translate-y-0.5 fill-current text-accent-600" />
        <strong className="font-semibold">{formatDecimal(stats.rating)}</strong> từ {formatNumber(stats.reviews)} đánh giá · {stats.doctors} bác sĩ · {stats.departments} chuyên khoa (dữ liệu minh họa)
      </>
    )
  );
}

interface AuthPageProps {
  title: string;
  description?: ReactNode;
  children: ReactNode;
}

export async function AuthPage(props: AuthPageProps) {
  return <AuthShell {...props} highlight={await hospitalHighlight()} />;
}
