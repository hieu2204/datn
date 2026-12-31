import { Shield, Wallet } from "lucide-react";
import type { Metadata } from "next";
import { PageHero } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { EmptyState } from "@/components/ui/states";
import { load, loadHospital } from "@/features/public/data";
import { LoadError } from "@/features/public/load-error";
import { PriceList } from "@/features/public/price-list";
import { ArrowLink } from "@/features/public/section";
import { serverApi } from "@/lib/api/server";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Bảng giá dịch vụ", description: "Phí khám, xét nghiệm và chẩn đoán hình ảnh. Giá minh họa cho đồ án." };

export default async function PricesPage() {
  const [{ data, error }, hospital] = await Promise.all([load(serverApi.get("/services")), loadHospital()]);
  return (
    <>
      <PageHero
        title="Bảng giá dịch vụ"
        icon={Wallet}
        breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Bảng giá" }]}
        description="Xem trước chi phí khám, xét nghiệm và chẩn đoán hình ảnh. Giá minh họa cho đồ án."
        image="/images/articles/xet-nghiem.webp"
      />
      <div className="container-page grid grid-cols-1 items-start gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_21rem] lg:gap-8 lg:py-10">
        {error !== undefined ? (
          <LoadError message={error} className="py-20" />
        ) : data.groups.length === 0 ? (
          <EmptyState title="Chưa có bảng giá" description="Bảng giá đang được cập nhật. Cần hỗ trợ, gọi 1900 0000." />
        ) : (
          <PriceList groups={data.groups} />
        )}
        <aside aria-label="Lưu ý về chi phí" className="flex flex-col gap-5 lg:sticky lg:top-24">
          <Alert tone="info" title="Thanh toán">
            {hospital.data?.policies.payment ?? "Thanh toán sau khi khám, bằng tiền mặt hoặc QR."} Phí khám của từng bác sĩ ghi ở hồ sơ bác sĩ.
          </Alert>
          <section className="rounded-lg border border-line bg-surface p-5 shadow-xs">
            <h2 className="flex items-center gap-2.5 font-semibold">
              <Shield aria-hidden className="size-5 text-teal-600" />
              Khám bằng BHYT
            </h2>
            <p className="mt-2 text-sm text-ink-muted">Mức chi trả tùy đối tượng và tuyến khám. Quầy tiếp đón kiểm tra thẻ khi bạn đến.</p>
            <ArrowLink href="/huong-dan/bhyt" className="mt-4">
              Xem hướng dẫn BHYT
            </ArrowLink>
          </section>
        </aside>
      </div>
    </>
  );
}
