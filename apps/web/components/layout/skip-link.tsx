export const MAIN_ID = "noi-dung";

export function SkipLink() {
  return (
    <a
      href={`#${MAIN_ID}`}
      className="sr-only z-70 rounded-md bg-primary-600 px-4 py-3 font-semibold text-on-primary focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
    >
      Tới nội dung chính
    </a>
  );
}
