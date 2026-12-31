import { FileText } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { InfoList } from "@/components/ui/info-list";
import { loadHospital } from "@/features/public/data";
import { legalLink, LegalPage, MailLink } from "@/features/public/legal-page";
import { LoadError } from "@/features/public/load-error";
import type { Schema } from "@/lib/api/types";
import { EMERGENCY_TEXT, SUPPORT_EMAIL } from "@/lib/site";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Điều khoản sử dụng" };

function BookingRules({ policies }: { policies: Schema<"HospitalPolicies"> }) {
  return (
    <InfoList
      className="rounded-md bg-subtle p-5"
      items={[
        { label: "Giữ chỗ khi chọn giờ", value: `${policies.hold_minutes} phút` },
        { label: "Đặt trước tối đa", value: `${policies.book_ahead_days} ngày` },
        { label: "Lịch sắp tới", value: `Tối đa ${policies.max_upcoming_per_account} lịch mỗi tài khoản` },
        { label: "Hồ sơ người khám", value: `Tối đa ${policies.max_patient_profiles} hồ sơ` },
        { label: "Đổi, hủy lịch", value: `Trước giờ khám ít nhất ${policies.change_cancel_min_hours} tiếng` },
        { label: "Số lần đổi lịch", value: `Tối đa ${policies.max_reschedules} lần mỗi lịch` },
        { label: "Tính vắng mặt", value: `Sau giờ hẹn ${policies.no_show_after_minutes} phút` },
        { label: "Khóa đặt lịch", value: `${policies.no_show_lock.lock_days} ngày, khi vắng ${policies.no_show_lock.count} lần trong ${policies.no_show_lock.window_days} ngày` },
        { label: "Đánh giá bác sĩ", value: `Trong ${policies.review_window_days} ngày sau khi khám xong` },
      ]}
    />
  );
}

export default async function TermsPage() {
  const { data, error } = await loadHospital();
  return (
    <LegalPage
      title="Điều khoản sử dụng"
      description="Quy định khi đặt lịch, đổi lịch và dùng trợ lý AI của An Tâm."
      icon={FileText}
      updated="26/12/2026"
      sections={[
        {
          id: "pham-vi",
          title: "Phạm vi dịch vụ",
          content: (
            <>
              <p>
                An Tâm là <strong>bệnh viện giả định</strong> trong đồ án tốt nghiệp. Bác sĩ, giá, lịch khám và đánh giá là dữ liệu minh họa. Lịch bạn đặt ở đây không tạo ra lượt khám thật.
              </p>
              <p>Khi cần khám hoặc cấp cứu, hãy liên hệ cơ sở y tế gần nhất hoặc gọi {EMERGENCY_TEXT}.</p>
            </>
          ),
        },
        {
          id: "tai-khoan",
          title: "Tài khoản",
          content: (
            <ul>
              <li>Bạn cần tài khoản để giữ chỗ và đặt lịch. Email được xác thực bằng mã 6 số.</li>
              <li>Bạn có thể lưu hồ sơ người thân khi được họ đồng ý, và chịu trách nhiệm về thông tin đã nhập.</li>
              <li>Khi đăng ký, bạn đồng ý riêng cho hai việc: điều khoản này và việc xử lý dữ liệu sức khỏe. Hệ thống lưu lại thời điểm và phiên bản bạn đã đồng ý.</li>
              <li>Giữ kín mật khẩu. Đổi mật khẩu sẽ đăng xuất mọi thiết bị khác.</li>
            </ul>
          ),
        },
        {
          id: "dat-doi-huy",
          title: "Đặt, đổi và hủy lịch",
          content: (
            <>
              {error !== undefined ? <LoadError message={error} className="py-6" /> : <BookingRules policies={data.policies} />}
              <p>Bấm Xác nhận đặt lịch là bạn đồng ý với các quy định ở trên. Khi đổi lịch, bạn giữ nguyên bác sĩ và mã lịch hẹn. Lịch bị khóa vì vắng mặt vẫn xem và hủy được như bình thường.</p>
              <p>
                <strong>Khi bệnh viện thay đổi lịch làm việc</strong> (bác sĩ nghỉ, ngày lễ), hệ thống báo cho bạn qua thư và thông báo. Bạn đổi hoặc hủy lịch đó lúc nào cũng được. Lần đổi này không tính vào số lần đổi, và lịch đó không bị tự động tính vắng mặt.
              </p>
            </>
          ),
        },
        { id: "chi-phi", title: "Chi phí", content: <p>{data?.policies.payment ?? "Đặt lịch trực tuyến không mất phí. Thanh toán sau khi khám, bằng tiền mặt hoặc QR."} Dịch vụ bác sĩ chỉ định được tính thêm vào phí khám. Chuyển khoản QR được xử lý qua payOS. Chúng tôi không lưu thông tin thẻ hay mật khẩu ngân hàng.</p> },
        {
          id: "tro-ly-ai",
          title: "Trợ lý AI",
          content: (
            <ul>
              <li>
                Trợ lý chỉ gợi ý chuyên khoa, tìm giờ khám và trích dẫn tài liệu. Trợ lý <strong>không chẩn đoán, không kê đơn</strong>.
              </li>
              <li>Lịch chỉ được tạo khi bạn bấm Xác nhận.</li>
              <li>Khi phát hiện dấu hiệu nguy hiểm, trợ lý hướng dẫn gọi {EMERGENCY_TEXT} và dừng đặt lịch trong cuộc trò chuyện đó. Việc nhận biết có thể sót, đừng chờ trợ lý khi bạn thấy nguy cấp.</li>
            </ul>
          ),
        },
        {
          id: "danh-gia",
          title: "Đánh giá",
          content: <p>Chỉ người đã khám xong mới gửi được đánh giá, mỗi lịch một lần. Đánh giá được kiểm duyệt trước khi hiện công khai và không hiện họ tên đầy đủ.</p>,
        },
        {
          id: "lien-he",
          title: "Liên hệ",
          content: (
            <p>
              Câu hỏi về điều khoản: <MailLink address={SUPPORT_EMAIL} />. Cách xử lý dữ liệu xem ở{" "}
              <Link href="/bao-mat" className={legalLink}>
                Chính sách bảo mật
              </Link>
              .
            </p>
          ),
        },
      ]}
    />
  );
}
