import { z } from "zod";

/* Luật nhập của tài khoản, khớp với app/schemas/base.py. API vẫn kiểm lại. */

export const emailField = z.string().trim().pipe(z.email("Email chưa đúng, ví dụ ten@example.com"));
export const fullNameField = z.string().trim().min(2, "Hãy nhập họ và tên").max(100, "Họ tên tối đa 100 ký tự");

export const normalizePhone = (value: string) => value.replace(/[\s.\-()]/g, "").replace(/^\+84/, "0");
export const phoneField = z.string().refine((value) => /^0\d{9}$/.test(normalizePhone(value)), "Số điện thoại gồm 10 chữ số, bắt đầu bằng 0");

export const passwordRules = [
  { label: "Ít nhất 8 ký tự", test: (value: string) => value.length >= 8 },
  { label: "Có chữ cái", test: (value: string) => /\p{L}/u.test(value) },
  { label: "Có chữ số", test: (value: string) => /\p{Nd}/u.test(value) },
];
export const newPasswordField = z
  .string()
  .max(128, "Mật khẩu tối đa 128 ký tự")
  .refine((value) => passwordRules.every((rule) => rule.test(value)), "Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số");
