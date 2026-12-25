import Image from "next/image";
import Link from "next/link";
import { serverApi } from "@/lib/api/server";
import { ArticleImage, ArticleMeta } from "../article-card";
import { load, loadHospital } from "../data";
import { bookingFaq } from "../faq";
import { LoadError } from "../load-error";
import { ArrowLink } from "../section";

export async function PrepareForVisit() {
  const { data, error } = await load(serverApi.get("/articles", { query: { page_size: 20 } }));
  const articles = data && [...data.items.filter((item) => item.image_url), ...data.items.filter((item) => !item.image_url)].slice(0, 3);
  return (
    <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1.1fr_1fr] lg:gap-12">
      <article className="group relative">
        <div className="relative aspect-2/1 overflow-hidden rounded-lg shadow-sm transition-shadow duration-300 group-hover:shadow-lg">
          <Image src="/images/articles/bhyt.webp" alt="" fill sizes="(min-width: 1024px) 50vw, 100vw" className="object-cover transition-transform duration-500 group-hover:scale-105 dark:brightness-90" />
        </div>
        <p className="eyebrow mt-5 text-primary-700">Bảo hiểm y tế</p>
        <h3 className="mt-2 text-2xl font-semibold group-hover:text-primary-700">
          <Link href="/huong-dan/bhyt" className="rounded-sm after:absolute after:inset-0">
            Khám BHYT cần mang giấy tờ gì?
          </Link>
        </h3>
        <p className="mt-2 text-sm text-ink-muted">Ba cách xuất trình thẻ BHYT, chuyển tuyến và phần bạn tự trả khi khám dịch vụ.</p>
      </article>
      {error !== undefined ? (
        <LoadError message={error} />
      ) : (
        <ul className="flex flex-col">
          {articles?.map((article) => (
            <li key={article.slug} className="group relative flex items-start gap-5 border-b border-line py-5 first:pt-0 last:border-b-0">
              <ArticleImage article={article} sizes="10rem" className="aspect-4/3 w-28 shrink-0 rounded-16 shadow-xs sm:w-40" />
              <div className="min-w-0">
                <ArticleMeta article={article} />
                <h3 className="mt-2 text-base font-semibold group-hover:text-primary-700 lg:text-lg">
                  <Link href={`/cam-nang/${article.slug}`} className="rounded-sm after:absolute after:inset-0">
                    {article.title}
                  </Link>
                </h3>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export async function HomeFaq() {
  const { data, error } = await loadHospital();
  return (
    <section aria-labelledby="hoi-dap-title" className="bg-primary-50">
      <div className="container-page grid grid-cols-1 gap-8 py-12 lg:grid-cols-[1fr_1.7fr] lg:py-20">
        <div>
          <h2 id="hoi-dap-title" className="text-2xl font-bold lg:text-3xl">
            Câu hỏi thường gặp
          </h2>
          <ArrowLink href="/ho-tro" className="mt-5">
            Xem tất cả và liên hệ hỗ trợ
          </ArrowLink>
        </div>
        {error !== undefined ? (
          <LoadError message={error} />
        ) : (
          <dl className="divide-y divide-primary-100">
            {bookingFaq(data.policies)
              .slice(0, 3)
              .map((item) => (
                <div key={item.id} className="py-5 first:pt-0 last:pb-0">
                  <dt className="font-semibold">{item.title}</dt>
                  <dd className="mt-2 text-sm text-ink-muted">{item.content}</dd>
                </div>
              ))}
          </dl>
        )}
      </div>
    </section>
  );
}
