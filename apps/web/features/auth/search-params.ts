export type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** Tham số lặp lại trên URL thì lấy giá trị đầu. */
export const firstParam = (value: string | string[] | undefined): string | null => (Array.isArray(value) ? value[0] : value) ?? null;
