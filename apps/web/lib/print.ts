/** Chỉ in khối `.print-area` chứa nút vừa bấm, luôn bằng nền sáng. */
export function printArea(from: HTMLElement) {
  const area = from.closest(".print-area");
  if (!area) return;
  const root = document.documentElement;
  const dark = root.classList.contains("dark");
  area.setAttribute("data-printing", "");
  root.classList.remove("dark");
  window.addEventListener(
    "afterprint",
    () => {
      area.removeAttribute("data-printing");
      if (dark) root.classList.add("dark");
    },
    { once: true },
  );
  window.print();
}
