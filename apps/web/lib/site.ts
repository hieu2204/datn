/* Thông tin cố định hiện ở khung trang. Trang cần số liệu sống (chính sách, giờ) thì gọi GET /hospital. */

export const SITE_NAME = "Bệnh viện An Tâm";
export const HOTLINE = "1900 0000";
export const HOTLINE_HOURS = "7:00 – 17:00";
/** Cấp cứu y tế đang chuyển dần từ 115 sang đầu số 113 nên nêu cả hai. Nguồn: docs/nguon-luat-cap-cuu.md. */
export const EMERGENCY_CALLS = ["115", "113"] as const;
export const EMERGENCY_TEXT = EMERGENCY_CALLS.join(" hoặc ");
export const SUPPORT_EMAIL = "hotro@antam.example";
export const ADDRESS = "Số 1 Đường Minh Họa, Quận Mẫu, TP. Đồ Án";

export const telHref = (number: string) => `tel:${number.replace(/\s/g, "")}`;

export interface NavLink {
  label: string;
  href: string;
}

export const mainNav: readonly NavLink[] = [
  { label: "Trang chủ", href: "/" },
  { label: "Chuyên khoa", href: "/chuyen-khoa" },
  { label: "Bác sĩ", href: "/bac-si" },
  { label: "Trợ lý AI", href: "/tro-ly" },
  { label: "Lịch của tôi", href: "/tai-khoan/lich-hen" },
];

export const footerNav: readonly {
  title: string;
  links: readonly NavLink[];
}[] = [
  {
    title: "Dịch vụ",
    links: [
      { label: "Đặt lịch khám", href: "/dat-lich" },
      { label: "Trợ lý AI", href: "/tro-ly" },
      { label: "Bảng giá dịch vụ", href: "/bang-gia" },
      { label: "Khám bảo hiểm y tế", href: "/huong-dan/bhyt" },
      { label: "Cẩm nang sức khỏe", href: "/cam-nang" },
      { label: "Quy trình khám bệnh", href: "/huong-dan/quy-trinh" },
    ],
  },
  {
    title: "Hỗ trợ",
    links: [
      { label: "Câu hỏi thường gặp", href: "/ho-tro" },
      { label: "Chính sách đổi, hủy lịch", href: "/dieu-khoan" },
      { label: "Hộp thư demo", href: "/hop-thu-demo" },
    ],
  },
];

/** Đường dẫn hiện tại có thuộc mục menu này không. "/" chỉ khớp chính nó. */
export function isActivePath(pathname: string, href: string): boolean {
  return pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
}
