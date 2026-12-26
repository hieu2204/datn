import { Clock, LifeBuoy, Mail, MapPin, MessageCircle, Phone, TriangleAlert } from "lucide-react";
import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { PageHero } from "@/components/layout/page-header";
import { Accordion } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { loadHospital } from "@/features/public/data";
import { bookingFaq } from "@/features/public/faq";
import { LoadError } from "@/features/public/load-error";
import { telHref } from "@/lib/site";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Hỗ trợ và liên hệ", description: "Câu hỏi thường gặp, số tổng đài, địa chỉ và giờ làm việc." };

export default async function SupportPage() {
  const { data: hospital, error } = await loadHospital();
  return (
    <>
      <PageHero
        title="Hỗ trợ và liên hệ"
        icon={LifeBuoy}
        breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Hỗ trợ" }]}
        description="Câu hỏi thường gặp khi đặt lịch, số tổng đài và giờ làm việc."
        image="/images/articles/bhyt.webp"
      />
      {error !== undefined ? (
        <LoadError message={error} className="py-20" />
      ) : (
        <div className="container-page py-8 lg:py-10">
          <ul className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {[
              { icon: Phone, tile: "bg-primary-50 text-primary-600", title: "Tổng đài đặt lịch", value: hospital.hotline, href: telHref(hospital.hotline), hint: "Trong giờ làm việc" },
              { icon: TriangleAlert, tile: "bg-danger-bg text-danger", title: "Cấp cứu", value: hospital.emergency, href: telHref(hospital.emergency), hint: hospital.hours.emergency },
              { icon: Mail, tile: "bg-teal-50 text-teal-700", title: "Email hỗ trợ", value: hospital.email, href: `mailto:${hospital.email}`, hint: "Gồm cả yêu cầu xóa dữ liệu" },
            ].map(({ icon: Icon, tile, title, value, href, hint }) => (
              <li key={title}>
                <a href={href} className="group flex h-full items-center gap-4 rounded-lg border border-line bg-surface p-5 shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-md">
                  <span aria-hidden className={`flex size-13 shrink-0 items-center justify-center rounded-16 ${tile}`}>
                    <Icon className="size-6" />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-13 text-ink-muted">{title}</span>
                    <span className="block text-lg font-semibold wrap-break-word group-hover:text-primary-700">{value}</span>
                    <span className="block text-13 text-ink-muted">{hint}</span>
                  </span>
                </a>
              </li>
            ))}
          </ul>
          <div className="mt-8 grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_26rem] lg:gap-8">
            <section aria-labelledby="hoi-dap" className="rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-8">
              <h2 id="hoi-dap" className="mb-2 text-2xl font-bold">
                Câu hỏi thường gặp
              </h2>
              <Accordion items={bookingFaq(hospital.policies)} defaultOpen="phi" />
            </section>
            <section id="lien-he" aria-labelledby="lien-he-title" className="scroll-mt-24 overflow-hidden rounded-lg border border-line bg-surface shadow-sm">
              <div className="relative h-44">
                <Image src="/images/facility/lobby.webp" alt="Sảnh bệnh viện, ảnh minh họa" fill sizes="(min-width: 1024px) 26rem, 100vw" className="object-cover dark:brightness-85" />
              </div>
              <div className="p-5 lg:p-6">
                <h2 id="lien-he-title" className="text-xl font-semibold">
                  Đến bệnh viện
                </h2>
                <p className="mt-4 flex items-start gap-3 text-sm">
                  <MapPin aria-hidden className="mt-0.5 size-4.5 shrink-0 text-primary-600" />
                  {hospital.address}
                </p>
                <ul className="mt-3 flex flex-col gap-2 text-sm">
                  {[hospital.hours.weekday, hospital.hours.saturday, hospital.hours.sunday].map((line) => (
                    <li key={line} className="flex items-start gap-3">
                      <Clock aria-hidden className="mt-0.5 size-4.5 shrink-0 text-primary-600" />
                      {line}
                    </li>
                  ))}
                </ul>
                <p className="mt-4 rounded-md bg-muted p-3.5 text-13 text-ink-muted">{hospital.note}</p>
                <Button asChild variant="soft" fullWidth className="mt-4">
                  <Link href="/tro-ly">
                    <MessageCircle aria-hidden />
                    Hỏi An Tâm AI
                  </Link>
                </Button>
              </div>
            </section>
          </div>
        </div>
      )}
    </>
  );
}
