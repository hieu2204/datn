import { ArrowRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { DeptTile } from "@/components/domain/dept-card";
import { DeptIcon } from "@/components/domain/dept-icon";
import { loadDepartments } from "../data";
import { LoadError } from "../load-error";

const FEATURED_ID = "nhi";

export async function DepartmentsList() {
  const { data, error } = await loadDepartments();
  if (error !== undefined) return <LoadError message={error} />;
  const featured = data.items.find(({ id }) => id === FEATURED_ID);
  const others = data.items.filter((item) => item !== featured);
  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_1.9fr] lg:gap-14">
      {featured && (
        <Link href={`/chuyen-khoa/${featured.id}`} className="group flex flex-col overflow-hidden rounded-lg bg-primary-50 shadow-xs transition-shadow duration-300 hover:shadow-lg">
          <span className="relative block min-h-52 flex-1 overflow-hidden rounded-br-[4rem] lg:min-h-72">
            <Image src="/images/articles/tre-sot.webp" alt="" fill sizes="(min-width: 1024px) 34vw, 100vw" className="object-cover object-[45%_center] transition-transform duration-500 group-hover:scale-105 dark:brightness-90" />
          </span>
          <span className="flex items-center justify-between gap-4 p-5 lg:p-6">
            <span>
              <span className="block text-xl font-semibold group-hover:text-primary-700">Nhi khoa</span>
              <span className="mt-1 block text-sm text-ink-muted">
                {featured.doctor_count} bác sĩ · {featured.location}
              </span>
            </span>
            <span aria-hidden className="flex size-11 shrink-0 items-center justify-center rounded-full bg-surface text-primary-700 shadow-xs transition-colors group-hover:bg-primary-600 group-hover:text-on-primary">
              <ArrowRight className="size-5" />
            </span>
          </span>
        </Link>
      )}
      <ul className="hidden content-between gap-x-8 sm:grid sm:grid-cols-2">
        {others.map((department) => (
          <li key={department.id} className="border-b border-line">
            <Link
              href={`/chuyen-khoa/${department.id}`}
              className="group -mx-3 flex min-h-14 items-center gap-4 rounded-md px-3 transition-colors hover:bg-primary-50 hover:text-primary-700"
            >
              <DeptIcon id={department.id} appearance="plain" className="transition-transform group-hover:scale-110" />
              <span className="flex-1 font-medium">{department.name}</span>
              <ArrowRight aria-hidden className="size-4.5 text-ink-muted transition-[transform,color] group-hover:translate-x-1 group-hover:text-primary-600" />
            </Link>
          </li>
        ))}
      </ul>
      <ul className="grid grid-cols-3 gap-2.5 sm:hidden">
        {others.map((department) => (
          <li key={department.id} className="flex">
            <DeptTile department={department} href={`/chuyen-khoa/${department.id}`} />
          </li>
        ))}
      </ul>
    </div>
  );
}
