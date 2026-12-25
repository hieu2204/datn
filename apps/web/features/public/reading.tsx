import { ExternalLink } from "lucide-react";
import { formatDate } from "@/lib/format";
import type { KbStatus } from "@/lib/api/types";
import { KbStatusBadge } from "@/components/domain/status-badge";
import { Alert } from "@/components/ui/alert";

/** Bỏ tiêu đề cấp 1 đầu bài vì trang đã có h1 riêng. */
export const withoutTitle = (markdown: string) => markdown.replace(/^\s*#\s[^\n]*\n+/, "");

const notices: Record<KbStatus, { tone: "warning" | "info"; text: string } | null> = {
  approved: null,
  needs_check: { tone: "warning", text: "Nội dung tóm tắt, cần đối chiếu văn bản gốc. Hãy hỏi quầy tiếp đón để biết chính xác trường hợp của bạn." },
  unreviewed: { tone: "warning", text: "Nội dung minh họa, chưa được bác sĩ rà soát. Không dùng thay cho tư vấn của bác sĩ." },
};

/** Nói rõ mức tin cậy của bài trước khi người đọc vào nội dung. */
export function TrustNotice({ status, className }: { status: KbStatus; className?: string }) {
  const notice = notices[status];
  return (
    notice && (
      <Alert tone={notice.tone} className={className}>
        {notice.text}
      </Alert>
    )
  );
}

interface SourceBoxProps {
  status: KbStatus;
  updatedAt: string;
  sources: readonly { title: string; ref: string | null }[];
}

const isWebLink = (ref: string | null): ref is string => ref !== null && /^https?:\/\//.test(ref);

export function SourceBox({ status, updatedAt, sources }: SourceBoxProps) {
  return (
    <section aria-label="Nguồn và cập nhật" className="rounded-lg border border-line bg-surface p-5 text-sm shadow-xs">
      <dl className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-3">
          <dt className="text-ink-muted">Cập nhật</dt>
          <dd className="font-medium">{formatDate(updatedAt)}</dd>
        </div>
        <div className="flex items-center justify-between gap-3">
          <dt className="text-ink-muted">Trạng thái</dt>
          <dd>
            <KbStatusBadge status={status} />
          </dd>
        </div>
      </dl>
      {sources.length > 0 && (
        <>
          <h2 className="mt-5 border-t border-line pt-4 font-semibold">Nguồn tham khảo</h2>
          <ol className="mt-3 flex list-decimal flex-col gap-2.5 pl-5 text-13 text-ink-muted marker:font-medium">
            {sources.map(({ title, ref }) => (
              <li key={title}>
                {isWebLink(ref) ? (
                  <a href={ref} target="_blank" rel="noreferrer noopener" className="rounded-sm text-primary-700 underline-offset-4 hover:underline">
                    {title}
                    <ExternalLink aria-label="(mở tab mới)" className="ml-1 inline size-3.5" />
                  </a>
                ) : (
                  title
                )}
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
