export interface Paged {
  items: readonly unknown[];
  page: number;
  page_size: number;
  total: number;
}

/** Trang trống dù vẫn còn dữ liệu (liên kết cũ, vừa hủy mục cuối của trang): số trang cuối cùng, ngược lại là null. */
export function lastPageIfPast({ items, page, page_size: pageSize, total }: Paged): number | null {
  return items.length === 0 && page > 1 && total > 0 ? Math.ceil(total / pageSize) : null;
}
