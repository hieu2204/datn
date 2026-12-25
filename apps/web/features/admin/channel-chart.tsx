"use client";

import { ChartColumn, Table2 } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { ApiResponse } from "@/lib/api/client";
import type { Channel } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDate, formatDateLong, formatDayMonth, formatNumber, formatWeekday } from "@/lib/format";
import { channelLabels } from "@/lib/labels";

type DayRow = ApiResponse<"get", "/admin/overview">["by_day"][number];

/*
  Thứ tự từ dưới lên, luôn cố định và cách nhau một khe trắng; số từng kênh đọc được ở chú giải nổi và dạng bảng.
  Bộ màu đã qua kiểm khoảng cách màu ở cả nền sáng và tối.
*/
const series: { channel: Channel; fill: string }[] = [
  { channel: "web", fill: "bg-primary-600" },
  { channel: "ai_chat", fill: "bg-teal-500 dark:bg-teal-600" },
  { channel: "counter", fill: "bg-accent-600 dark:bg-[color-mix(in_srgb,var(--accent-500)_92%,var(--bg-surface))]" },
];

const totalOf = (day: DayRow) => day.web + day.ai_chat + day.counter;

/** Vạch chia tròn số: bước 1, 2, 5 nhân lũy thừa 10, tối đa 5 vạch. */
export function axisTicks(max: number): number[] {
  const rough = Math.max(1, max) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = Math.max(1, ([1, 2, 5, 10].find((factor) => factor * power >= rough) ?? 10) * power);
  return Array.from({ length: Math.ceil(Math.max(1, max) / step) + 1 }, (_, index) => index * step);
}

export function ChannelChart({ days, className }: { days: readonly DayRow[]; className?: string }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <Card radius="lg" className={cn("flex min-w-0 flex-col", className)}>
      <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-2">
        <h2 className="text-lg font-semibold">Lịch hẹn theo ngày và kênh đặt</h2>
        <div className="flex items-center gap-4">
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-13 text-ink-muted" aria-label="Chú giải">
            {series.map(({ channel, fill }) => (
              <li key={channel} className="flex items-center gap-1.5">
                <span aria-hidden className={cn("size-3.5 rounded-[3px]", fill)} />
                {channelLabels[channel]}
              </li>
            ))}
          </ul>
          <Button variant="ghost" size="icon-sm" aria-pressed={asTable} aria-label={asTable ? "Xem dạng biểu đồ" : "Xem dạng bảng"} title={asTable ? "Xem dạng biểu đồ" : "Xem dạng bảng"} onClick={() => setAsTable((value) => !value)}>
            {asTable ? <ChartColumn aria-hidden /> : <Table2 aria-hidden />}
          </Button>
        </div>
      </div>
      {asTable ? <DataView days={days} /> : <Columns days={days} />}
    </Card>
  );
}

function Columns({ days }: { days: readonly DayRow[] }) {
  const [active, setActive] = useState<number | null>(null);
  const highest = Math.max(0, ...days.map(totalOf));
  const ticks = axisTicks(highest);
  const top = ticks.at(-1) ?? 1;
  const dense = days.length > 10;
  const every = Math.ceil(days.length / 8);
  const day = active === null ? undefined : days[active];

  function handleKey(event: KeyboardEvent) {
    const last = days.length - 1;
    const next = { ArrowRight: Math.min(last, (active ?? -1) + 1), ArrowLeft: Math.max(0, (active ?? last + 1) - 1), Home: 0, End: last }[event.key];
    if (event.key === "Escape") setActive(null);
    if (next === undefined) return;
    event.preventDefault();
    setActive(next);
  }

  return (
    <div className="mt-6 grid flex-1 grid-cols-[auto_minmax(0,1fr)] grid-rows-[minmax(15rem,1fr)_auto] gap-x-3">
      <div aria-hidden className="relative w-6 text-right text-xs text-ink-muted tabular-nums">
        {ticks.map((tick) => (
          <span key={tick} className="absolute right-0 translate-y-1/2" style={{ bottom: `${(tick / top) * 100}%` }}>
            {tick}
          </span>
        ))}
      </div>
      <div
        role="group"
        tabIndex={0}
        aria-label={`Biểu đồ cột chồng, ${days.length} ngày, cao nhất ${highest} lịch một ngày. Dùng phím mũi tên để đọc từng ngày.`}
        onKeyDown={handleKey}
        onFocus={(event) => event.currentTarget.matches(":focus-visible") && setActive((value) => value ?? 0)}
        onBlur={() => setActive(null)}
        onPointerLeave={() => setActive(null)}
        className="relative rounded-sm"
      >
        {ticks.map((tick) => (
          <span key={tick} aria-hidden className={cn("absolute inset-x-0 border-t", tick === 0 ? "border-line-strong" : "border-line")} style={{ bottom: `${(tick / top) * 100}%` }} />
        ))}
        <div className="absolute inset-0 flex">
          {days.map((item, index) => {
            const total = totalOf(item);
            const labeled = total > 0 && (!dense || total === highest);
            return (
              <div
                key={item.date}
                data-testid={`cot-${item.date}`}
                onPointerEnter={() => setActive(index)}
                onPointerDown={() => setActive(index)}
                className={cn("relative flex h-full min-w-0 flex-1 flex-col items-center justify-end rounded-t-8 transition-colors", active === index && "bg-primary-50")}
              >
                {item.closed && total === 0 ? (
                  <span className={cn("pb-1.5 text-13 text-ink-muted", dense && "text-xs [writing-mode:vertical-rl] max-sm:hidden")}>Nghỉ</span>
                ) : (
                  <>
                    {labeled && <span className="mb-1.5 text-13 font-semibold tabular-nums">{total}</span>}
                    <div
                      className={cn(
                        "flex w-[68%] max-w-10 origin-bottom flex-col-reverse gap-0.5 overflow-hidden rounded-t-[4px] transition-transform duration-500 ease-out-soft starting:scale-y-0",
                        dense && "w-[72%]",
                      )}
                      style={{ height: `${(total / top) * 100}%` }}
                    >
                      {series.map(({ channel, fill }) => item[channel] > 0 && <div key={channel} className={fill} style={{ flexGrow: item[channel], flexBasis: 0 }} />)}
                    </div>
                  </>
                )}
              </div>
            );
          })}
        </div>
        {day && active !== null && <Tip day={day} position={(active + 0.5) / days.length} />}
        <p className="sr-only" aria-live="polite">
          {day && `${formatDateLong(day.date)}: ${day.closed && totalOf(day) === 0 ? "nghỉ" : `${totalOf(day)} lịch, ${series.map(({ channel }) => `${channelLabels[channel]} ${day[channel]}`).join(", ")}`}`}
        </p>
      </div>
      <span />
      <div aria-hidden className="mt-2 flex text-center text-xs text-ink-muted tabular-nums">
        {days.map((item, index) => (
          <span key={item.date} className="min-w-0 flex-1 whitespace-nowrap">
            {index % every === 0 && (
              // Màn hẹp bỏ cách một nhãn, nếu không các ngày đè lên nhau.
              <span className={cn("block", dense && index % (every * 2) !== 0 && "max-sm:hidden", active === index && "font-semibold text-ink")}>
                {formatWeekday(item.date, "short")}
                <span className={cn("block", !dense && "xl:inline")}> {formatDayMonth(item.date)}</span>
              </span>
            )}
          </span>
        ))}
      </div>
    </div>
  );
}

function Tip({ day, position }: { day: DayRow; position: number }) {
  const total = totalOf(day);
  const left = position < 0.5;
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute top-1 z-10 w-44 animate-fade-in rounded-md border border-line bg-surface p-3 text-13 shadow-lg"
      // Đặt bên cạnh cột đang xem để không che chính cột đó.
      style={left ? { left: `calc(${position * 100}% + 1.75rem)` } : { right: `calc(${(1 - position) * 100}% + 1.75rem)` }}
    >
      <p className="text-ink-muted">
        {formatWeekday(day.date)}, {formatDayMonth(day.date)}
      </p>
      <p className="mt-0.5 text-base font-semibold">{day.closed && total === 0 ? "Bệnh viện nghỉ" : `${total} lịch hẹn`}</p>
      {total > 0 && (
        <ul className="mt-2 flex flex-col-reverse gap-1.5 border-t border-line pt-2">
          {series.map(({ channel, fill }) => (
            <li key={channel} className="flex items-center gap-2">
              <span className={cn("h-2.5 w-3.5 rounded-[2px]", fill)} />
              <span className="flex-1 text-ink-muted">{channelLabels[channel]}</span>
              <span className="font-semibold tabular-nums">{day[channel]}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function DataView({ days }: { days: readonly DayRow[] }) {
  return (
    <div className="mt-4 max-h-80 overflow-auto rounded-md border border-line">
      <table className="w-full text-right text-sm tabular-nums">
        <caption className="sr-only">Số lịch hẹn theo ngày và kênh đặt</caption>
        <thead className="sticky top-0 bg-muted text-ink-muted">
          <tr>
            <th scope="col" className="px-4 py-2.5 text-left font-medium">
              Ngày
            </th>
            {series.map(({ channel }) => (
              <th key={channel} scope="col" className="px-3 py-2.5 font-medium">
                {channelLabels[channel]}
              </th>
            ))}
            <th scope="col" className="px-4 py-2.5 font-medium">
              Tổng
            </th>
          </tr>
        </thead>
        <tbody>
          {days.map((day) => (
            <tr key={day.date} className="border-t border-line">
              <th scope="row" className="px-4 py-2 text-left font-normal">
                {formatWeekday(day.date, "short")} {formatDate(day.date)}
                {day.closed && <span className="text-ink-muted"> · Nghỉ</span>}
              </th>
              {series.map(({ channel }) => (
                <td key={channel} className="px-3 py-2 text-ink-muted">
                  {formatNumber(day[channel])}
                </td>
              ))}
              <td className="px-4 py-2 font-semibold">{formatNumber(totalOf(day))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
