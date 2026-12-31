import { ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { legalLink, LegalPage, MailLink } from "@/features/public/legal-page";
import { SUPPORT_EMAIL } from "@/lib/site";

export const metadata: Metadata = { title: "Chính sách bảo mật" };

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Chính sách bảo mật"
      description="Hệ thống lưu gì, ai xem được, gửi cho ai và bạn yêu cầu xóa ra sao."
      icon={ShieldCheck}
      updated="31/12/2026"
      sections={[
        {
          id: "du-lieu",
          title: "Dữ liệu được lưu",
          content: (
            <>
              <ul>
                <li>
                  <strong>Tài khoản:</strong> họ tên, email, số điện thoại. Mật khẩu chỉ lưu dạng băm Argon2id, không đọc ngược lại được.
                </li>
                <li>
                  <strong>Đăng nhập bằng Google</strong> (nếu bạn chọn): hệ thống nhận họ tên, email và mã tài khoản từ Google. Google biết bạn đã đăng nhập vào An Tâm, nhưng không nhận thông tin khám.
                </li>
                <li>
                  <strong>Hồ sơ người khám:</strong> họ tên, quan hệ, ngày sinh, giới tính, số điện thoại. Mã thẻ BHYT chỉ lưu dạng đã che bớt số.
                </li>
                <li>
                  <strong>Lịch hẹn:</strong> bác sĩ, giờ khám, lý do khám, ghi chú của bác sĩ và đánh giá của bạn.
                </li>
                <li>
                  <strong>Sau khi khám:</strong> kết quả khám, đơn thuốc, dịch vụ đã làm và phiếu thu.
                </li>
                <li>
                  <strong>Địa chỉ IP:</strong> dùng để đếm số lần đăng nhập, gửi mã và chat, chống dò mật khẩu và gửi hàng loạt. Bộ đếm được xóa sau khoảng một ngày.
                </li>
                <li>
                  <strong>Lịch sử đồng ý:</strong> mỗi lần bạn đồng ý hoặc rút lại, hệ thống lưu việc gì, lúc nào và phiên bản nội dung.
                </li>
                <li>
                  <strong>Thư đã tạo:</strong> địa chỉ nhận và nội dung thư xác nhận, nhắc lịch, mã xác thực.
                </li>
                <li>
                  <strong>Trò chuyện với trợ lý:</strong> nội dung sau khi đã che số điện thoại, số căn cước, mã thẻ BHYT và email.
                </li>
              </ul>
              <p>Đây là bản demo của đồ án. Vui lòng không nhập thông tin sức khỏe thật.</p>
            </>
          ),
        },
        {
          id: "muc-dich",
          title: "Mục đích và sự đồng ý",
          content: (
            <>
              <p>Dữ liệu chỉ dùng để đặt và quản lý lịch khám, nhắc lịch, tiếp đón tại quầy và trả lời câu hỏi của bạn. Không dùng để quảng cáo, không bán cho bên khác.</p>
              <p>
                Lý do khám, thẻ BHYT và ghi chú của bác sĩ là <strong>dữ liệu cá nhân nhạy cảm</strong>. Vì vậy khi đăng ký, bạn đồng ý riêng cho việc này, tách khỏi Điều khoản sử dụng. Gửi nội dung trò chuyện cho Claude là lời đồng ý thứ ba, không bắt buộc.
              </p>
            </>
          ),
        },
        {
          id: "ai-xem",
          title: "Ai xem được",
          content: (
            <ul>
              <li>Bạn xem được dữ liệu trong tài khoản của mình.</li>
              <li>Lễ tân xem thông tin để tiếp đón, số điện thoại và thẻ BHYT được che một phần, và không thấy lý do khám. Khi cần gọi cho bạn, lễ tân phải bấm riêng để xem đủ số, và lần bấm đó được ghi lại.</li>
              <li>Bác sĩ xem lý do khám, ghi chú, kết quả và đơn thuốc của lịch do mình khám, kể cả những lần bạn khám với bác sĩ đó trước đây.</li>
              <li>Quản trị viên xem được nhật ký trò chuyện đã che thông tin cá nhân.</li>
              <li>
                <strong>Nhật ký thao tác:</strong> hệ thống ghi lại khi nhân viên mở lịch hẹn hoặc hồ sơ, đặt, đổi, hủy lịch hộ và check-in. Việc xem danh sách, tìm lịch được ghi gộp, mỗi người một dòng trong 10 phút.
              </li>
            </ul>
          ),
        },
        {
          id: "tro-ly-ai",
          title: "Trợ lý AI và bên nhận dữ liệu",
          content: (
            <>
              <p>
                Trợ lý có hai chế độ. Ở <strong>chế độ cơ bản</strong>, câu hỏi được xử lý ngay trên máy chủ của hệ thống, không gửi ra ngoài.
              </p>
              <p>
                Khi chế độ <strong>Claude</strong> được bật và bạn đã đồng ý, nội dung trò chuyện (đã che số điện thoại, số căn cước, mã thẻ BHYT và email) được gửi tới <strong>Anthropic</strong>, công ty cung cấp mô hình Claude, có máy chủ ở nước ngoài. Với mô hình đang chọn mặc định (claude-opus-5-6), Anthropic lưu dữ liệu này <strong>30 ngày</strong>.
              </p>
              <p>
                Che tự động có thể sót, nên đừng gõ họ tên hay thông tin nhận dạng vào khung chat. Bạn rút lại đồng ý bất cứ lúc nào ở{" "}
                <Link href="/tai-khoan/cai-dat" className={legalLink}>
                  Cài đặt tài khoản
                </Link>
                ; khi đó trợ lý quay về chế độ cơ bản.
              </p>
            </>
          ),
        },
        {
          id: "thanh-toan",
          title: "Thanh toán bằng mã QR",
          content: (
            <p>
              Khi bạn trả bằng mã QR, hệ thống gửi tới <strong>payOS</strong>, cổng thanh toán trung gian, số tiền, mã đơn, nội dung chuyển khoản và đường dẫn trang lịch hẹn (có mã lịch). Không gửi tên bạn, lý do khám hay kết quả khám. Ngân hàng và payOS xử lý giao dịch theo chính sách của họ; chúng tôi không nhận số thẻ hay mật khẩu ngân hàng.
            </p>
          ),
        },
        {
          id: "email",
          title: "Email",
          content: (
            <p>
              Hệ thống gửi mã xác thực, thư xác nhận, nhắc lịch và báo thay đổi lịch tới email của bạn.
            </p>
          ),
        },
        {
          id: "thoi-han",
          title: "Thời hạn lưu",
          content: (
            <ul>
              <li>Cuộc trò chuyện với trợ lý: mặc định 90 ngày kể từ lần nhắn cuối, sau đó tự xóa.</li>
              <li>Phiên đăng nhập: 12 giờ, hoặc 30 ngày nếu bạn chọn Ghi nhớ đăng nhập.</li>
              <li>Lịch sử đồng ý, thư đã tạo và nhật ký thao tác của nhân viên: hệ thống chưa tự xóa.</li>
              <li>Tài khoản, hồ sơ và lịch hẹn: tới khi bạn xóa tài khoản hoặc bản demo được đặt lại. Sau khi xóa, lịch đã khám, kết quả khám, đơn thuốc, ghi chú của bác sĩ và phiếu thu được giữ ở dạng không còn gắn với tên bạn. Hệ thống tự che họ tên, số điện thoại, email và số giấy tờ trong phần chữ, nhưng che tự động có thể sót.</li>
            </ul>
          ),
        },
        {
          id: "cookie",
          title: "Cookie",
          content: <p>Trang chỉ dùng cookie cần thiết: một cookie phiên đăng nhập và một cookie nhận ra cuộc trò chuyện của khách, và cookie ngắn hạn trong lúc đăng ký hoặc đăng nhập bằng Google. Đăng xuất sẽ xóa cả hai cookie đầu. Lựa chọn giao diện sáng, tối lưu trong trình duyệt của bạn. Không có cookie quảng cáo hay theo dõi.</p>,
        },
        {
          id: "quyen",
          title: "Quyền của bạn",
          content: (
            <>
              <p>
                Bạn xem, sửa thông tin và tải bản sao dữ liệu ở{" "}
                <Link href="/tai-khoan/cai-dat" className={legalLink}>
                  Cài đặt tài khoản
                </Link>
                . Bản sao gồm cả kết quả khám, đơn thuốc, dịch vụ đã làm và phiếu thu của bạn; ghi chú nội bộ của bác sĩ không nằm trong đó.
              </p>
              <p>
                <strong>Rút lại đồng ý với Claude:</strong> tắt ngay ở Cài đặt tài khoản.
              </p>
              <p>
                <strong>Rút lại đồng ý xử lý dữ liệu sức khỏe, hoặc xóa dữ liệu:</strong> bạn tự xóa tài khoản trong mục Cài đặt, hoặc gửi yêu cầu rút đồng ý tới <MailLink address={SUPPORT_EMAIL} /> từ email đã đăng ký. Rút lại đồng ý dữ liệu sức khỏe thì bạn không đặt lịch trực tuyến được nữa.
              </p>
            </>
          ),
        },
      ]}
    />
  );
}
