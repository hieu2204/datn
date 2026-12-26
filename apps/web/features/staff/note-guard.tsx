"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { toast, toastError } from "@/components/ui/toast";
import { useLogout, useMe } from "@/lib/session";
import { useNoteSaver, useNoteState } from "./note-drafts";

const NOTE_PAGE = "/bs";
const LOGOUT = '[data-testid="staff-logout"]';

/** Hỏi trước khi bác sĩ rời trang mà ghi chú khám chưa nằm ở máy chủ. */
export function NoteGuard() {
  const router = useRouter();
  const pathname = usePathname();
  const { mutate: logOut } = useLogout();
  const { me } = useMe();
  const saver = useNoteSaver();
  const { failed, unsaved } = useNoteState();
  const [leave, setLeave] = useState<{ href: string } | "logout" | null>(null);
  const [saving, setSaving] = useState(false);

  const doctor = me?.id;
  useEffect(() => {
    if (doctor) saver.claim(doctor);
  }, [doctor, saver]);

  // Lượt lưu cuối hỏng sau khi đã sang trang khác thì ở đây mới có chỗ để báo.
  const failedElsewhere = failed && pathname !== NOTE_PAGE;
  useEffect(() => {
    if (!failedElsewhere) return;
    toast.error("Ghi chú khám chưa lưu được", { description: "Ghi chú vẫn còn trên máy này.", action: { label: "Mở lại", onClick: () => router.push(NOTE_PAGE) } });
  }, [failedElsewhere, router]);

  useEffect(() => {
    if (!unsaved) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  useEffect(() => {
    if (!unsaved) return;
    // Bắt ở window, pha capture: chạy trước Link của Next và trước nút Đăng xuất.
    function intercept(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      if (!(event.target instanceof Element)) return;
      const logout = event.target.closest<HTMLElement>(LOGOUT);
      const link = event.target.closest<HTMLAnchorElement>("a[href]");
      const stop = () => {
        event.preventDefault();
        event.stopPropagation();
      };
      if (logout) {
        // Đăng xuất là mất phiên, nên phải lưu xong cả phần vừa gõ rồi mới đi tiếp.
        stop();
        void saver.flush().then((ok) => (ok ? logOut(undefined, { onError: toastError }) : setLeave("logout")));
      } else if (link && failed && window.location.pathname === NOTE_PAGE && link.origin === window.location.origin && link.target !== "_blank" && link.pathname !== NOTE_PAGE) {
        // Chỉ hỏi khi lưu đã lỗi; phần đang chờ lưu vẫn tiếp tục chạy sau khi chuyển trang.
        stop();
        setLeave({ href: link.pathname + link.search + link.hash });
      }
    }
    window.addEventListener("click", intercept, true);
    return () => window.removeEventListener("click", intercept, true);
  }, [unsaved, failed, logOut, saver]);

  function go() {
    setLeave(null);
    if (leave === "logout") {
      // Người dùng đã chấp nhận bỏ; không xóa thì trình duyệt còn hỏi thêm lần nữa.
      saver.clear();
      logOut(undefined, { onError: toastError });
    } else if (leave) router.push(leave.href);
  }

  async function retry() {
    setSaving(true);
    const ok = await saver.flush();
    setSaving(false);
    if (ok) go();
  }

  return (
    <Dialog
      open={leave !== null}
      onOpenChange={(open) => !open && setLeave(null)}
      dismissible={!saving}
      title="Ghi chú khám chưa lưu được"
      description="Ghi chú đang nằm trên máy này. Đăng xuất hoặc tải lại trang là mất."
      data-testid="note-leave-dialog"
      footer={
        <>
          <Button
            variant="ghost"
            className="text-danger"
            disabled={saving}
            onClick={go}
          >
            Vẫn rời trang
          </Button>
          <Button variant="secondary" disabled={saving} onClick={() => setLeave(null)}>
            Ở lại
          </Button>
          <Button loading={saving} onClick={() => void retry()}>
            Lưu lại rồi đi
          </Button>
        </>
      }
    >
      {failed && !saving && <Alert tone="warning">Hãy kiểm tra mạng rồi bấm “Lưu lại rồi đi”.</Alert>}
    </Dialog>
  );
}
