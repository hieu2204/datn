import Link from "next/link";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/cn";

/*
  Dùng cho bài cẩm nang, hướng dẫn, kho tri thức. react-markdown không dựng HTML thô;
  ảnh bị bỏ để nội dung không gọi ra máy chủ ngoài.
*/
const components: Components = {
  h1: ({ children }) => <h2 className="mt-10 mb-3 text-2xl font-semibold first:mt-0">{children}</h2>,
  h2: ({ children }) => <h2 className="mt-10 mb-3 text-xl font-semibold first:mt-0">{children}</h2>,
  h3: ({ children }) => <h3 className="mt-7 mb-2 text-lg font-semibold first:mt-0">{children}</h3>,
  h4: ({ children }) => <h4 className="mt-5 mb-2 font-semibold first:mt-0">{children}</h4>,
  p: ({ children }) => <p className="my-4 first:mt-0 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="my-4 list-disc space-y-1.5 pl-6 marker:text-primary-600">{children}</ul>,
  ol: ({ children }) => <ol className="my-4 list-decimal space-y-1.5 pl-6 marker:font-medium marker:text-primary-700">{children}</ol>,
  strong: ({ children }) => <strong className="font-semibold text-ink">{children}</strong>,
  blockquote: ({ children }) => <blockquote className="my-5 rounded-md bg-primary-50 px-5 py-4 text-ink">{children}</blockquote>,
  hr: () => <hr className="my-8" />,
  code: ({ children }) => <code className="rounded-sm bg-muted px-1.5 py-0.5 text-[0.9em]">{children}</code>,
  table: ({ children }) => (
    <div className="my-5 overflow-x-auto rounded-md border border-line">
      <table className="w-full border-collapse text-left text-sm">{children}</table>
    </div>
  ),
  th: ({ children }) => <th className="bg-muted px-4 py-2.5 font-medium text-ink-muted">{children}</th>,
  td: ({ children }) => <td className="border-t border-line px-4 py-2.5">{children}</td>,
  img: () => null,
  a: ({ href = "", children }) => {
    const classes = "font-medium text-primary-700 underline underline-offset-4 hover:text-primary-600";
    if (href.startsWith("/") && !href.startsWith("//")) {
      return (
        <Link href={href} className={classes}>
          {children}
        </Link>
      );
    }
    return (
      <a href={href} target="_blank" rel="noreferrer noopener" className={classes}>
        {children}
      </a>
    );
  },
};

export function Markdown({ children, className }: { children: string; className?: string }) {
  return (
    <div className={cn("text-base text-ink [overflow-wrap:anywhere]", className)}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {children}
      </ReactMarkdown>
    </div>
  );
}
