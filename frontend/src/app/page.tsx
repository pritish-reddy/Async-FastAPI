import Link from "next/link";
import { catalogPage, filters } from "@/lib/catalog";
import { href } from "@/lib/store";
import { Hero } from "@/features/store/hero";
import { Card, Toolbar } from "@/features/store/catalog";
import { Empty, Unavailable } from "@/components/common";
export default async function Home({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const query = filters(await searchParams);
  const invalid =
    query.min_price &&
    query.max_price &&
    Number(query.min_price) > Number(query.max_price);
  const page = invalid ? null : await catalogPage(query);
  return (
    <>
      {!Object.keys(query).length && <Hero items={page?.items ?? []} />}
      <section id="products" aria-label="Products">
        <Toolbar query={query} />
        {invalid ? (
          <Empty
            title="Check your prices"
            text="Minimum price must be below or equal to maximum price."
          />
        ) : !page ? (
          <Unavailable />
        ) : page.items.length ? (
          <div className="grid">
            {page.items.map((item) => (
              <Card key={item.id} item={item} />
            ))}
          </div>
        ) : (
          <Empty
            title="No products found"
            text={
              Object.keys(query).length
                ? "Try another search or reset your filters."
                : "Check back soon for new arrivals."
            }
          />
        )}
        {page && page.total_pages > 1 && (
          <div className="pagination">
            {page.page > 1 && (
              <Link
                className="secondary"
                href={href(query, { page: String(page.page - 1) })}
              >
                Previous
              </Link>
            )}
            {page.page} / {page.total_pages}
            {page.page < page.total_pages && (
              <Link
                className="secondary"
                href={href(query, { page: String(page.page + 1) })}
              >
                Next
              </Link>
            )}
          </div>
        )}
        {page && page.items.some((p) => p.id < 0) && (
          <p className="notice">
            Local catalog preview · Connect FastAPI to sign in and place real
            orders.
          </p>
        )}
      </section>
    </>
  );
}
