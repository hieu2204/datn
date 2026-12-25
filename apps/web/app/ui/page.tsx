import { ArrowRight, CalendarSearch, Plus, Stethoscope } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  AppointmentCard,
  AppointmentDetails,
  AppointmentQr,
  AppointmentTimeline,
} from "@/components/domain/appointment";
import { DeptCard, DeptTile } from "@/components/domain/dept-card";
import { DeptIcon } from "@/components/domain/dept-icon";
import { DoctorBanner, DoctorCard, DoctorFeature, DoctorRow } from "@/components/domain/doctor-card";
import { Price } from "@/components/domain/price";
import { Rating, RatingDistribution, Stars } from "@/components/domain/rating";
import { CriteriaScores, ReviewItem } from "@/components/domain/review-item";
import { StatCard } from "@/components/domain/stat-card";
import { EngineBadge, KbStatusBadge, ReviewStatusBadge, StatusBadge, TriageBadge } from "@/components/domain/status-badge";
import { Stepper } from "@/components/domain/stepper";
import { AiMark, LogoMark } from "@/components/layout/logo";
import { PageHeader, PageHero } from "@/components/layout/page-header";
import { PublicShell } from "@/components/layout/public-shell";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge, CountBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { SearchInput } from "@/components/ui/input";
import { Markdown } from "@/components/ui/markdown";
import { Pagination } from "@/components/ui/pagination";
import { Skeleton, SkeletonText } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/states";
import { appointmentStatusLabels } from "@/lib/labels";
import type { AppointmentStatus } from "@/lib/api/types";
import { BookingDemo, FeedbackDemo, FormDemo, NavigationDemo, TableDemo } from "./demos";
import { appointment, departments, doctors, review } from "./samples";
import { Row, Section } from "./section";

export const metadata: Metadata = { title: "Thư viện giao diện" };

const swatches = [
  "bg-primary-50", "bg-primary-100", "bg-primary-200", "bg-primary-400", "bg-primary-600", "bg-primary-700", "bg-primary-900",
  "bg-teal-50", "bg-teal-100", "bg-teal-300", "bg-teal-500", "bg-teal-600", "bg-teal-700",
  "bg-accent-50", "bg-accent-100", "bg-accent-500", "bg-accent-600", "bg-accent-700",
  "bg-page", "bg-surface", "bg-subtle", "bg-muted", "bg-inverse",
  "bg-success", "bg-success-bg", "bg-warning", "bg-warning-bg", "bg-danger", "bg-danger-bg",
];

const typography = [
  ["text-6xl font-bold", "Display 56"], ["text-5xl font-bold", "Display 44"], ["text-4xl font-bold", "Display 40"], ["text-3xl font-bold", "Display 32"],
  ["text-2xl font-semibold", "Heading 24"], ["text-xl font-semibold", "Heading 20"], ["text-lg font-semibold", "Heading 18"],
  ["text-base", "Body 16"], ["text-sm", "Body 14"], ["text-13", "Caption 13"], ["text-xs", "Caption 12"], ["eyebrow", "Eyebrow 12"],
] as const;

const markdown = `## Khám BHYT cần mang gì?

Mang **thẻ BHYT** và giấy tờ tùy thân có ảnh. Xem thêm [quy trình khám](/huong-dan/quy-trinh).

- Thẻ BHYT hoặc ứng dụng VssID
- Giấy chuyển tuyến (nếu có)

| Trường hợp | Giấy tờ |
|---|---|
| Khám lần đầu | Thẻ BHYT |
`;

export default function UiPage() {
  const [doctor, doctorWithoutPhoto] = doctors;
  if (!doctor || !doctorWithoutPhoto) return null;
  return (
    <PublicShell>
      <PageHero
        breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Thư viện giao diện" }]}
        icon={Stethoscope}
        title="Thư viện giao diện"
        description="Mọi component dùng chung, với dữ liệu mẫu. Nút trăng, mặt trời ở đầu trang đổi sáng và tối."
        image="/images/hero/consult.webp"
      >
        <SearchInput aria-label="Tìm bác sĩ" placeholder={'Tìm theo tên bác sĩ, ví dụ "Lê Minh"'} className="border-line" />
      </PageHero>

      <div className="container-page">
        <Section id="mau" title="Màu và chữ">
          <ul className="grid grid-cols-4 gap-3 sm:grid-cols-6 lg:grid-cols-10">
            {swatches.map((name) => (
              <li key={name} className="text-xs text-ink-muted">
                <span className={`mb-1 block h-12 rounded-8 border border-line ${name}`} />
                {name.slice(3)}
              </li>
            ))}
          </ul>
          <div className="flex flex-col gap-2">
            {typography.map(([classes, label]) => (
              <p key={label} className={`${classes} truncate`}>
                {label}: Đặt giờ khám
              </p>
            ))}
          </div>
        </Section>

        <Section id="nut" title="Nút và nhãn">
          <Row label="Năm kiểu chính">
            <Button>Đặt lịch</Button>
            <Button variant="secondary">Xem hồ sơ</Button>
            <Button variant="ghost">Hủy lịch</Button>
            <Button variant="danger">Hủy lịch hẹn</Button>
            <Button variant="accent">Gọi vào</Button>
          </Row>
          <Row label="Biến thể và trạng thái">
            <Button variant="danger-outline">Hủy lịch</Button>
            <Button variant="soft">Xem nhật ký</Button>
            <Button variant="link">Xóa lọc</Button>
            <Button loading>Đang gửi</Button>
            <Button disabled>Đã khóa</Button>
            <Button size="sm">Nhỏ</Button>
            <Button size="lg" asChild>
              <Link href="/ui">
                Tiếp tục
                <ArrowRight aria-hidden />
              </Link>
            </Button>
            <Button size="icon" variant="secondary" aria-label="Thêm">
              <Plus aria-hidden />
            </Button>
          </Row>
          <Row label="Trạng thái lịch hẹn">
            {(Object.keys(appointmentStatusLabels) as AppointmentStatus[]).map((status) => (
              <StatusBadge key={status} status={status} />
            ))}
          </Row>
          <Row label="Nhãn khác">
            <ReviewStatusBadge status="pending" />
            <KbStatusBadge status="needs_check" />
            <TriageBadge level="red" />
            <EngineBadge engine="basic" />
            <Badge tone="accent">Nổi bật</Badge>
            <Badge tone="outline">Tăng huyết áp</Badge>
            <CountBadge count={2} label="lịch" />
            <CountBadge count={120} label="thông báo" tone="danger" />
          </Row>
          <Row label="Ảnh đại diện và dấu hiệu">
            <Avatar name="Nguyễn Văn An" size="xs" />
            <Avatar name="Trần Thị Hoa" size="sm" />
            <Avatar name="Lê Minh" src="/images/doctors/le-minh.webp" size="md" />
            <Avatar name="Lê Quân" size="lg" tone="primary" />
            <LogoMark />
            <AiMark />
          </Row>
        </Section>

        <Section id="bieu-mau" title="Biểu mẫu">
          <FormDemo />
        </Section>

        <Section id="phan-hoi" title="Thông báo và trạng thái">
          <div className="grid gap-4 md:grid-cols-2">
            <Alert title="Nhắc lịch qua email">Bạn sẽ nhận email nhắc trước giờ khám 24 giờ và 2 giờ.</Alert>
            <Alert tone="success" title="Đặt lịch thành công">BK-20261215-0042 · 09:00</Alert>
            <Alert tone="warning" title="Cần đối chiếu">Nội dung này chưa đối chiếu với văn bản mới nhất.</Alert>
            <Alert tone="danger" title="Giờ này vừa có người đặt" action={<Button size="sm" variant="secondary">Chọn giờ khác</Button>}>
              Hãy chọn một trong các giờ gần nhất.
            </Alert>
          </div>
          <FeedbackDemo />
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <EmptyState icon={CalendarSearch} title="Chưa có lịch sắp tới" description="Đặt lịch để xem ở đây." action={<Button>Đặt lịch khám</Button>} />
            </Card>
            <Card>
              <div className="flex items-center gap-4">
                <Skeleton className="size-18 rounded-full" />
                <SkeletonText className="flex-1" />
              </div>
              <Skeleton className="mt-6 h-40 rounded-md" />
            </Card>
          </div>
        </Section>

        <Section id="dieu-huong" title="Điều hướng">
          <NavigationDemo />
          <Pagination page={3} pageSize={5} total={37} unit="bác sĩ" hrefFor={(page) => `/ui?trang=${page}#dieu-huong`} />
          <Card>
            <Markdown>{markdown}</Markdown>
          </Card>
          <PageHeader title="Lịch của tôi" icon={Stethoscope} description="Thứ Ba, 15/12/2026" actions={<Button variant="secondary">Hàng đợi</Button>} />
        </Section>

        <Section id="khoa" title="Chuyên khoa">
          <Row>
            {departments.map((department) => (
              <DeptIcon key={department.id} id={department.id} />
            ))}
          </Row>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {departments.slice(0, 4).map((department) => (
              <DeptCard key={department.id} department={department} href="/ui#khoa" />
            ))}
          </div>
          <div className="grid grid-cols-3 gap-2.5 md:grid-cols-5 lg:grid-cols-8">
            {departments.map((department) => (
              <DeptTile key={department.id} department={department} href="/ui#khoa" />
            ))}
          </div>
        </Section>

        <Section id="bac-si" title="Bác sĩ">
          <DoctorCard doctor={doctor} />
          <DoctorCard doctor={doctorWithoutPhoto} />
          <div className="grid gap-6 lg:grid-cols-2">
            <DoctorFeature doctor={doctor} />
            <div className="flex flex-col gap-4">
              <DoctorRow doctor={doctor} meta="Tim mạch · 9 giờ trống · 300.000đ" />
              <DoctorRow doctor={doctorWithoutPhoto} />
              <DoctorBanner doctor={doctor} yearsExperience={doctor.years_experience} />
              <Row>
                <Rating value={4.9} count={128} />
                <Stars value={4} />
                <Price value={150_000} from />
              </Row>
            </div>
          </div>
        </Section>

        <Section id="dat-lich" title="Đặt lịch">
          <Stepper steps={["Chọn khoa, bác sĩ", "Chọn ngày giờ", "Người đi khám", "Xác nhận"]} current={2} />
          <BookingDemo />
        </Section>

        <Section id="lich-hen" title="Lịch hẹn">
          <AppointmentCard
            appointment={appointment}
            href="/ui#lich-hen"
            actions={
              <>
                <Button variant="secondary">Đổi lịch</Button>
                <Button variant="ghost">Hủy lịch</Button>
              </>
            }
          />
          <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
            <div className="flex flex-col gap-6">
              <AppointmentDetails
                appointment={appointment}
                actions={
                  <>
                    <Button variant="secondary">Đổi lịch</Button>
                    <Button variant="danger-outline">Hủy lịch</Button>
                  </>
                }
              />
              <Card>
                <CardHeader title="Tiến trình lịch hẹn" />
                <AppointmentTimeline items={appointment.timeline} />
              </Card>
            </div>
            <Card radius="lg">
              <CardHeader title="Mã check-in" />
              {appointment.qr_token && <AppointmentQr qrToken={appointment.qr_token} code={appointment.code} />}
            </Card>
          </div>
          <Card>
            <CardHeader title="Đánh giá từ người bệnh" action={<Button variant="link">Xem tất cả</Button>} />
            <RatingDistribution distribution={{ 5: 122, 4: 4, 3: 1, 2: 1, 1: 0 }} className="mb-5 max-w-xl" />
            <CriteriaScores criteria={review.criteria} />
            <div className="mt-4">
              <ReviewItem review={review} />
            </div>
          </Card>
        </Section>

        <Section id="nhan-vien" title="Nhân viên">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard emphasis label="Tổng lịch hôm nay" value={42} hint="18 web · 15 trợ lý AI · 9 tại quầy" />
            <StatCard label="Đã đến" value={18} hint="Đã check-in" />
            <StatCard label="Đặt qua trợ lý AI" value="38%" hint="97 trên 254 lịch" progress={{ value: 38, tone: "teal" }} />
            <StatCard label="Tỷ lệ vắng mặt" value="6,3%" hint="16 lịch" progress={{ value: 6.3, tone: "accent" }} />
          </div>
          <TableDemo />
          <Row label="Khung trang đầy đủ (mở riêng)">
            {["patient", "receptionist", "doctor", "admin", "auth"].map((name) => (
              <Button key={name} asChild variant="secondary" size="sm">
                <Link href={`/ui/khung/${name}`}>{name}</Link>
              </Button>
            ))}
          </Row>
        </Section>
      </div>
    </PublicShell>
  );
}
