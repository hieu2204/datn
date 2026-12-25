"use client";

import { SearchX } from "lucide-react";
import Link from "next/link";
import { bhytCoverageLabels } from "@/lib/labels";
import type { BhytCoverage, Schema, Service } from "@/lib/api/types";
import { Price } from "@/components/domain/price";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ChipGroup } from "@/components/ui/chip";
import { SearchInput } from "@/components/ui/input";
import { EmptyState } from "@/components/ui/states";
import { DataTable, type Column } from "@/components/ui/table";
import { fold } from "./fold";
import { useUrlParams } from "./use-url-params";

const ALL = "all";
const coverageTones: Record<BhytCoverage, BadgeTone> = { yes: "success", no: "neutral", depends: "warning" };

const coverage = ({ bhyt }: Service) => <Badge tone={coverageTones[bhyt]}>{bhytCoverageLabels[bhyt]}</Badge>;

export function PriceList({ groups }: { groups: readonly Schema<"ServiceGroup">[] }) {
  const [params, setParams] = useUrlParams();
  const text = params.get("q") ?? "";
  const group = params.get("nhom") ?? ALL;
  const needle = fold(text);
  const shown = groups
    .filter(({ name }) => group === ALL || name === group)
    .map(({ name, items }) => ({ name, items: items.filter((item) => fold(`${item.name} ${item.code} ${item.note ?? ""}`).includes(needle)) }))
    .filter(({ items }) => items.length > 0);

  const columns: Column<Service>[] = [
    {
      key: "name",
      header: "Dịch vụ",
      strong: true,
      cell: (item) => (
        <>
          <span className="block">{item.name}</span>
          {item.note && <span className="block text-13 font-normal text-ink-muted">{item.note}</span>}
        </>
      ),
    },
    { key: "bhyt", header: "BHYT chi trả", cell: coverage, nowrap: true, className: "w-44" },
    { key: "price", header: "Giá", align: "right", cell: (item) => <Price value={item.price} from={item.price_from} />, nowrap: true, className: "w-48" },
  ];

  return (
    <div>
      <SearchInput aria-label="Tìm dịch vụ" value={text} maxLength={100} placeholder="Tìm dịch vụ, ví dụ “siêu âm tim”" onChange={(event) => setParams({ q: event.target.value }, { replace: true })} className="h-12 shadow-xs" />
      <ChipGroup
        aria-label="Nhóm dịch vụ"
        className="mt-4"
        value={group}
        onValueChange={(value) => setParams({ nhom: value === ALL ? null : value })}
        options={[{ value: ALL, label: "Tất cả" }, ...groups.map(({ name }) => ({ value: name, label: name }))]}
      />
      {shown.length === 0 ? (
        <EmptyState
          icon={SearchX}
          className="mt-6 rounded-lg border border-line bg-surface shadow-xs"
          title="Không có dịch vụ phù hợp"
          description="Thử từ khác hoặc hỏi trợ lý về dịch vụ bạn cần."
          action={
            <>
              <Button onClick={() => setParams({ q: null, nhom: null })}>Xem tất cả dịch vụ</Button>
              <Button asChild variant="secondary">
                <Link href="/tro-ly">Hỏi An Tâm AI</Link>
              </Button>
            </>
          }
        />
      ) : (
        shown.map(({ name, items }) => (
          <section key={name} aria-label={name} className="mt-8">
            <h2 className="mb-3 flex items-baseline gap-3 text-xl font-semibold">
              {name}
              <span className="text-13 font-normal text-ink-muted">{items.length} dịch vụ</span>
            </h2>
            <DataTable
              caption={`Bảng giá ${name}`}
              columns={columns}
              rows={items}
              rowKey={(item) => item.code}
              renderCard={(item) => (
                <div className="flex items-start justify-between gap-4 rounded-md border border-line bg-surface p-4 shadow-xs">
                  <div className="min-w-0">
                    <p className="font-medium">{item.name}</p>
                    {item.note && <p className="mt-0.5 text-13 text-ink-muted">{item.note}</p>}
                    <p className="mt-2 flex items-center gap-2 text-13 text-ink-muted">BHYT {coverage(item)}</p>
                  </div>
                  <Price value={item.price} from={item.price_from} />
                </div>
              )}
            />
          </section>
        ))
      )}
    </div>
  );
}
