import type { Schema } from "@/lib/api/types";
import { EMERGENCY_TEXT } from "@/lib/site";

export interface FaqItem {
  id: string;
  title: string;
  content: string;
}

/** Câu hỏi thường gặp. Mọi con số lấy từ chính sách đang áp dụng, không viết cứng. */
export function bookingFaq(policies: Schema<"HospitalPolicies">): FaqItem[] {
  return [
    { id: "phi", title: "Đặt lịch trực tuyến có mất phí không?", content: `Không. ${policies.payment}` },
    {
      id: "nguoi-than",
      title: "Tôi có thể đặt lịch cho người thân không?",
      content: `Có. Ở bước chọn người khám, chọn hồ sơ người thân hoặc thêm hồ sơ mới. Mỗi tài khoản lưu tối đa ${policies.max_patient_profiles} hồ sơ.`,
    },
    {
      id: "doi-lich",
      title: "Tôi có thể đổi hoặc hủy lịch ở đâu?",
      content: `Vào Lịch của tôi, chọn lịch hẹn rồi bấm Đổi lịch hoặc Hủy lịch. Cần làm trước giờ khám ít nhất ${policies.change_cancel_min_hours} tiếng; mỗi lịch đổi được tối đa ${policies.max_reschedules} lần.`,
    },
    {
      id: "giu-cho",
      title: "Vì sao giờ tôi chọn chỉ được giữ một lúc?",
      content: `Hệ thống giữ giờ bạn chọn trong ${policies.hold_minutes} phút để bạn điền thông tin. Quá thời gian này mà chưa xác nhận, giờ khám mở lại cho người khác.`,
    },
    {
      id: "den-muon",
      title: "Đến muộn thì sao?",
      content: `Muộn dưới ${policies.no_show_after_minutes} phút vẫn được khám nhưng có thể phải chờ. Quá ${policies.no_show_after_minutes} phút, lịch được tính là vắng mặt. Vắng ${policies.no_show_lock.count} lần trong ${policies.no_show_lock.window_days} ngày thì tạm khóa đặt lịch trực tuyến ${policies.no_show_lock.lock_days} ngày.`,
    },
    {
      id: "dat-truoc",
      title: "Tôi đặt trước được bao lâu và bao nhiêu lịch?",
      content: `Đặt trước tối đa ${policies.book_ahead_days} ngày. Mỗi tài khoản có tối đa ${policies.max_upcoming_per_account} lịch sắp tới cùng lúc, tính cả lịch của người thân.`,
    },
    {
      id: "danh-gia",
      title: "Khi nào tôi đánh giá được bác sĩ?",
      content: `Sau khi khám xong, trong vòng ${policies.review_window_days} ngày. Đánh giá được kiểm duyệt trước khi hiện ở hồ sơ bác sĩ.`,
    },
    {
      id: "tro-ly",
      title: "Trợ lý AI có thay bác sĩ được không?",
      content: `Không. Trợ lý gợi ý chuyên khoa và tìm giờ khám, không chẩn đoán và không kê đơn. Có dấu hiệu nguy hiểm, hãy gọi ${EMERGENCY_TEXT} ngay.`,
    },
  ];
}
