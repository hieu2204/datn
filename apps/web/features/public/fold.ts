/** Bỏ dấu và chữ hoa để tìm: "Tiêu hóa" → "tieu hoa". Cùng luật với `fold` của API. */
export function fold(text: string): string {
  return text
    .toLowerCase()
    .replaceAll("đ", "d")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}
