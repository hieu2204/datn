"use client";

import type { ReactNode } from "react";
import type { Department } from "@/lib/api/types";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { Checkbox } from "@/components/ui/choice";
import { ChipGroup } from "@/components/ui/chip";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { feeOptions, genderOptions, PARAM, sessionOptions, titleOptions, type DoctorFilters } from "./filters";

const ALL = "all";

interface FilterPanelProps {
  filters: DoctorFilters;
  departments: readonly Pick<Department, "id" | "name">[];
  dates: { today: string; max: string } | null;
  onChange: (changes: Record<string, string | string[] | null>) => void;
}

function CheckGroup<T extends string>({ legend, options, values, onChange }: { legend: string; options: readonly { value: T; label: ReactNode }[]; values: readonly T[]; onChange: (values: T[]) => void }) {
  return (
    <fieldset>
      <legend className="mb-1.5 text-sm font-medium text-ink-muted">{legend}</legend>
      <div className="flex flex-col lg:gap-1">
        {options.map(({ value, label }) => (
          <Checkbox
            key={value}
            label={label}
            checked={values.includes(value)}
            onCheckedChange={(checked) => onChange(checked ? [...values, value] : values.filter((item) => item !== value))}
          />
        ))}
      </div>
    </fieldset>
  );
}

/** Các ô lọc; giá trị nằm trên URL nên panel không giữ trạng thái riêng. */
export function FilterPanel({ filters, departments, dates, onChange }: FilterPanelProps) {
  return (
    <div className="flex flex-col gap-5">
      <Field label="Chuyên khoa">
        <Select
          value={filters.departmentId ?? ALL}
          onValueChange={(value) => onChange({ [PARAM.department]: value === ALL ? null : value })}
          options={[{ value: ALL, label: "Tất cả chuyên khoa" }, ...departments.map(({ id, name }) => ({ value: id, label: name }))]}
        />
      </Field>
      <Field
          label="Ngày khám"
          action={
            filters.date && (
              <Button variant="link" size="sm" className="touch-target text-13" onClick={() => onChange({ [PARAM.date]: null, [PARAM.session]: null })}>
                Bỏ ngày
              </Button>
            )
          }
        >
          <DatePicker
            value={filters.date}
            today={dates?.today ?? ""}
            min={dates?.today}
            max={dates?.max}
            disabled={!dates}
            onChange={(date) => onChange({ [PARAM.date]: date })}
          />
        </Field>
      <fieldset disabled={!filters.date}>
        <legend className="mb-2 text-sm font-medium text-ink-muted">Buổi</legend>
        <ChipGroup
          aria-label="Buổi khám"
          value={filters.session ?? ALL}
          onValueChange={(value) => onChange({ [PARAM.session]: value === ALL ? null : value })}
          options={[{ value: ALL, label: "Cả ngày" }, ...sessionOptions]}
        />
        {!filters.date && <p className="mt-2 text-13 text-ink-muted">Chọn ngày khám trước để lọc theo buổi.</p>}
      </fieldset>
      <CheckGroup legend="Học hàm, học vị" options={titleOptions} values={filters.titles} onChange={(values) => onChange({ [PARAM.title]: values })} />
      <CheckGroup legend="Giới tính bác sĩ" options={genderOptions} values={filters.genders} onChange={(values) => onChange({ [PARAM.gender]: values })} />
      <CheckGroup legend="Phí khám" options={feeOptions} values={filters.fees} onChange={(values) => onChange({ [PARAM.fee]: values })} />
      <fieldset>
        <legend className="mb-1.5 text-sm font-medium text-ink-muted">Bảo hiểm y tế</legend>
        <Checkbox label="Có nhận khám BHYT" checked={filters.bhyt} onCheckedChange={(checked) => onChange({ [PARAM.bhyt]: checked ? "1" : null })} />
      </fieldset>
    </div>
  );
}
