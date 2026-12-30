"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImageUp } from "lucide-react";
import { useRef } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { DOCTORS_KEY, type AdminDoctor } from "./shared";

const MAX_SIDE = 900;
const TYPES = "image/jpeg,image/png,image/webp";

/** Thu nhỏ ở trình duyệt để ảnh chụp điện thoại vài MB vẫn gửi được. Trả base64 của JPEG. */
async function shrink(file: File): Promise<string> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Trình duyệt không xử lý được ảnh");
  // JPEG không có nền trong suốt: không tô thì phần trong suốt thành đen.
  context.fillStyle = "white";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  return canvas.toDataURL("image/jpeg", 0.85).split(",")[1] ?? "";
}

export function PhotoUpload({ doctor }: { doctor: AdminDoctor }) {
  const input = useRef<HTMLInputElement>(null);
  const client = useQueryClient();
  const mutation = useMutation({
    mutationFn: async (file: File) => api.put("/admin/doctors/{doctor_id}/photo", { params: { doctor_id: doctor.id }, body: { image: await shrink(file) } }),
    onSuccess: () => {
      toast.success("Đã đổi ảnh bác sĩ");
      for (const queryKey of [DOCTORS_KEY, ["doctors"], ["doctor", doctor.id]]) void client.invalidateQueries({ queryKey });
    },
  });
  return (
    <div className="flex flex-col items-start gap-2">
      <input
        ref={input}
        type="file"
        accept={TYPES}
        className="sr-only"
        tabIndex={-1}
        aria-label="Tệp ảnh bác sĩ"
        data-testid="anh-bac-si"
        onChange={(event) => {
          const file = event.target.files?.[0];
          // Xóa lựa chọn để chọn lại đúng tệp đó vẫn chạy.
          event.target.value = "";
          if (file) mutation.mutate(file);
        }}
      />
      <Button type="button" variant="secondary" size="sm" loading={mutation.isPending} onClick={() => input.current?.click()}>
        <ImageUp aria-hidden />
        {doctor.photo_url ? "Đổi ảnh" : "Tải ảnh lên"}
      </Button>
      {mutation.isError && <Alert tone="danger">{fieldErrors(mutation.error).image ?? errorMessage(mutation.error)}</Alert>}
    </div>
  );
}
