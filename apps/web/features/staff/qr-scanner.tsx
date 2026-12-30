"use client";

import jsQR from "jsqr";
import { Camera } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";

const SCAN_EVERY_MS = 200;
const MAX_WIDTH = 640;

function cameraError(error: unknown): string {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError") return "Trình duyệt đang chặn camera. Hãy cho phép rồi mở lại, hoặc nhập mã lịch bằng tay.";
  if (name === "NotFoundError") return "Máy này không có camera. Hãy nhập mã lịch bằng tay.";
  return "Không mở được camera. Camera có thể đang được ứng dụng khác dùng.";
}

/** Xem hình camera và đọc mã ngay trong trình duyệt; hình không gửi đi đâu. */
function Viewfinder({ accept, onFound }: { accept: RegExp; onFound: (text: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [wrong, setWrong] = useState(false);

  useEffect(() => {
    let stopped = false;
    let stream: MediaStream | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const canvas = document.createElement("canvas");

    function scan() {
      const element = video.current;
      if (stopped || !element) return;
      const context = canvas.getContext("2d", { willReadFrequently: true });
      if (context && element.videoWidth > 0) {
        const scale = Math.min(1, MAX_WIDTH / element.videoWidth);
        canvas.width = Math.round(element.videoWidth * scale);
        canvas.height = Math.round(element.videoHeight * scale);
        context.drawImage(element, 0, 0, canvas.width, canvas.height);
        const image = context.getImageData(0, 0, canvas.width, canvas.height);
        const found = jsQR(image.data, image.width, image.height);
        if (found?.data) {
          if (accept.test(found.data)) {
            stopped = true;
            onFound(found.data);
            return;
          }
          setWrong(true);
        }
      }
      timer = setTimeout(scan, SCAN_EVERY_MS);
    }

    async function start() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
        // Hộp có thể đã đóng trong lúc chờ người dùng cho phép.
        if (stopped || !video.current) return stream.getTracks().forEach((track) => track.stop());
        video.current.srcObject = stream;
        await video.current.play();
        scan();
      } catch (cause) {
        if (!stopped) setError(cameraError(cause));
      }
    }
    void start();

    return () => {
      stopped = true;
      clearTimeout(timer);
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [accept, onFound]);

  if (error) return <Alert tone="warning">{error}</Alert>;
  return (
    <div className="flex flex-col gap-3">
      <video ref={video} muted playsInline aria-label="Hình từ camera" className="aspect-4/3 w-full rounded-md bg-muted object-cover" />
      {wrong && <Alert tone="warning">Mã này không phải mã check-in của An Tâm.</Alert>}
      <p className="text-sm text-ink-muted">Đưa mã QR của người bệnh vào giữa khung hình. Trên điện thoại, hãy tăng độ sáng màn hình.</p>
    </div>
  );
}

export function QrScanner({ accept, onFound, disabled }: { accept: RegExp; onFound: (text: string) => void; disabled?: boolean }) {
  const [open, setOpen] = useState(false);
  // Giữ một hàm cố định để camera không bị mở lại mỗi lần trang vẽ lại.
  const latest = useRef(onFound);
  useEffect(() => {
    latest.current = onFound;
  });
  const [found] = useState(() => (text: string) => {
    setOpen(false);
    latest.current(text);
  });
  return (
    <Dialog
      open={open}
      onOpenChange={setOpen}
      title="Quét mã QR check-in"
      trigger={
        <Button variant="secondary" size="lg" disabled={disabled} data-testid="open-camera">
          <Camera aria-hidden />
          Quét bằng camera
        </Button>
      }
    >
      <Viewfinder accept={accept} onFound={found} />
    </Dialog>
  );
}
