import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Skeleton } from "./skeleton";

/* Các mảnh rời khi cần bảng đặc biệt; bảng thường dùng DataTable. */

export function Table({ className, children, ...props }: ComponentProps<"table">) {
  return (
    <div className="overflow-hidden rounded-16 border border-line bg-surface shadow-xs">
      <div className="relative overflow-x-auto">
        <table className={cn("w-full border-collapse text-left text-sm", className)} {...props}>
          {children}
        </table>
      </div>
    </div>
  );
}

export function Th({ className, ...props }: ComponentProps<"th">) {
  return <th scope="col" className={cn("bg-muted px-3 py-3 font-medium whitespace-nowrap text-ink-muted first:pl-5 last:pr-5", className)} {...props} />;
}

export function Tr({ className, ...props }: ComponentProps<"tr">) {
  return <tr className={cn("border-t border-line transition-colors hover:bg-subtle", className)} {...props} />;
}

export function Td({ className, ...props }: ComponentProps<"td">) {
  return <td className={cn("px-3 py-3 align-middle text-ink-muted first:pl-5 last:pr-5", className)} {...props} />;
}

export interface Column<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  /** Cột chính: chữ đậm màu mực. */
  strong?: boolean;
  align?: "left" | "right" | "center";
  /** Không ngắt dòng: mã lịch, giờ, số tiền. */
  nowrap?: boolean;
  className?: string;
}

interface DataTableProps<T> {
  columns: readonly Column<T>[];
  rows: readonly T[];
  rowKey: (row: T) => string;
  /** Mô tả bảng cho trình đọc màn hình. */
  caption: string;
  loading?: boolean;
  /** Hiện khi không có dòng nào, thường là <EmptyState>. */
  empty?: ReactNode;
  /** Bản thẻ cho màn dưới 768px; không truyền thì bảng cuộn ngang trong khung. */
  renderCard?: (row: T) => ReactNode;
  rowClassName?: (row: T) => string | undefined;
  skeletonRows?: number;
  "data-testid"?: string;
}

const alignments = { left: "text-left", right: "text-right", center: "text-center" };

export function DataTable<T>({ columns, rows, rowKey, caption, loading = false, empty, renderCard, rowClassName, skeletonRows = 5, ...rest }: DataTableProps<T>) {
  if (!loading && rows.length === 0 && empty) {
    return (
      <div {...rest} className="rounded-16 border border-line bg-surface">
        {empty}
      </div>
    );
  }
  return (
    <div {...rest} aria-busy={loading || undefined}>
      {renderCard && (
        <ul className="flex flex-col gap-3 md:hidden" aria-label={caption}>
          {loading
            ? Array.from({ length: 3 }, (_, index) => (
                <li key={index}>
                  <Skeleton className="h-32 rounded-md" />
                </li>
              ))
            : rows.map((row) => <li key={rowKey(row)}>{renderCard(row)}</li>)}
        </ul>
      )}
      <div className={cn(renderCard && "hidden md:block")}>
        <Table>
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <Th key={column.key} className={cn(alignments[column.align ?? "left"], column.className)}>
                  {column.header}
                </Th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading
              ? Array.from({ length: skeletonRows }, (_, index) => (
                  <Tr key={index}>
                    {columns.map((column) => (
                      <Td key={column.key} className="py-4.5">
                        <Skeleton className="h-4 w-4/5" />
                      </Td>
                    ))}
                  </Tr>
                ))
              : rows.map((row) => (
                  <Tr key={rowKey(row)} className={rowClassName?.(row)}>
                    {columns.map((column) => (
                      <Td key={column.key} className={cn(alignments[column.align ?? "left"], column.strong && "font-medium text-ink", column.nowrap && "whitespace-nowrap", column.className)}>
                        {column.cell(row)}
                      </Td>
                    ))}
                  </Tr>
                ))}
          </tbody>
        </Table>
      </div>
    </div>
  );
}
