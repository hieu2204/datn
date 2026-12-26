import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { UpcomingBand } from "@/features/account/upcoming-band";
import { AiIntro, SampleChat } from "@/features/public/home/ai-section";
import { AskAiForm } from "@/features/public/home/ask-ai-form";
import { DepartmentsList } from "@/features/public/home/departments-section";
import { DoctorsThisWeek } from "@/features/public/home/doctors-section";
import { BeforeVisit, BookingSteps, Commitments } from "@/features/public/home/guide-sections";
import { HeroSearch } from "@/features/public/home/hero";
import { HeroSlider } from "@/features/public/home/hero-slider";
import { HomeFaq, PrepareForVisit } from "@/features/public/home/reading-sections";
import { Shortcuts } from "@/features/public/home/shortcuts";
import { Reveal } from "@/features/public/reveal";
import { Section } from "@/features/public/section";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: { absolute: "Bệnh viện An Tâm · Đặt lịch khám trực tuyến" } };

const block = (className: string) => (
  <LoadingRegion>
    <Skeleton className={className} />
  </LoadingRegion>
);

export default function HomePage() {
  return (
    <>
      <UpcomingBand className="md:hidden" />
      <HeroSlider />
      <div className="bg-surface">
        <div className="container-page relative z-10 -mt-12 pb-8 md:-mt-28 lg:-mt-32 lg:pb-10">
          <Suspense fallback={block("h-52 rounded-lg shadow-lg")}>
            <HeroSearch />
          </Suspense>
        </div>
      </div>
      <UpcomingBand className="hidden md:block" />
      <Shortcuts />

      <section aria-labelledby="trieu-chung-title" className="bg-page">
        <Reveal stagger className="container-page grid grid-cols-1 gap-7 py-12 lg:grid-cols-[1fr_1.7fr] lg:gap-14 lg:py-20">
          <div>
            <p className="eyebrow text-primary-700">Chưa biết khám khoa nào?</p>
            <h2 id="trieu-chung-title" className="mt-3 text-2xl font-bold">
              Bạn đang gặp vấn đề gì?
            </h2>
            <p className="mt-2 max-w-md text-ink-muted">Mô tả bằng lời của bạn. An Tâm AI gợi ý khoa phù hợp và tìm giờ khám giúp bạn, không cần biết tên khoa.</p>
          </div>
          <AskAiForm />
        </Reveal>
      </section>

      <Section id="khoa" title="Bạn muốn khám khoa nào?" tone="surface" link={{ href: "/chuyen-khoa", label: "Xem tất cả chuyên khoa" }}>
        <Suspense fallback={block("h-104 rounded-lg")}>
          <DepartmentsList />
        </Suspense>
      </Section>

      <Section id="bac-si" title="Bác sĩ có lịch trong tuần" link={{ href: "/bac-si", label: "Tìm tất cả bác sĩ" }}>
        <Suspense fallback={block("h-104 rounded-lg")}>
          <DoctorsThisWeek />
        </Suspense>
      </Section>

      <section aria-labelledby="ai-title" className="bg-ai text-on-dark">
        <div className="container-page grid grid-cols-1 items-center gap-10 py-14 lg:grid-cols-[1fr_1.05fr] lg:gap-20 lg:py-20">
          <AiIntro />
          <Suspense fallback={block("h-80 rounded-2xl opacity-20")}>
            <SampleChat />
          </Suspense>
        </div>
      </section>

      <Section id="cac-buoc" plain eyebrow="Chỉ 3 bước" title="Đặt lịch khám như thế nào?" description="Không cần gọi điện hay xếp hàng lấy số.">
        <Suspense fallback={block("h-72 rounded-lg")}>
          <BookingSteps />
        </Suspense>
      </Section>

      <Suspense fallback={null}>
        <BeforeVisit />
      </Suspense>

      <Section id="cam-ket" plain eyebrow="Cam kết" title="Vì sao chọn An Tâm" description="Thông tin rõ ràng, quy trình minh bạch, dữ liệu của bạn được bảo vệ.">
        <Suspense fallback={block("h-52 rounded-lg")}>
          <Commitments />
        </Suspense>
      </Section>

      <Section id="chuan-bi" title="Chuẩn bị cho buổi khám" tone="surface" link={{ href: "/cam-nang", label: "Xem cẩm nang" }}>
        <Suspense fallback={block("h-80 rounded-lg")}>
          <PrepareForVisit />
        </Suspense>
      </Section>

      <Suspense fallback={null}>
        <HomeFaq />
      </Suspense>
    </>
  );
}
