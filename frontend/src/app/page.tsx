import { Suspense } from "react";
import Link from "next/link";
import { catalogPage, filters } from "@/lib/catalog";
import { href, type Query } from "@/lib/store";
import type { Catalog } from "@/lib/types";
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
  const catalog = invalid ? null : catalogPage(query);
  return (
    <>
      {!Object.keys(query).length && catalog && (
        <Suspense fallback={<Hero items={[]} />}>
          <Featured catalog={catalog} />
        </Suspense>
      )}
      <section id="products" aria-label="Products">
        <Toolbar query={query} />
        {invalid ? (
          <Empty
            title="Check your prices"
            text="Minimum price must be below or equal to maximum price."
          />
        ) : (
          catalog && (
            <Suspense
              key={new URLSearchParams(query).toString()}
              fallback={
                <p className="notice" role="status">
                  Loading products…
                </p>
              }
            >
              <CatalogResults catalog={catalog} query={query} />
            </Suspense>
          )
        )}
      </section>
    </>
  );
}

async function Featured({ catalog }: { catalog: Promise<Catalog | null> }) {
  return <Hero items={(await catalog)?.items ?? []} />;
}

async function CatalogResults({
  catalog,
  query,
}: {
  catalog: Promise<Catalog | null>;
  query: Query;
}) {
  const page = await catalog;
  if (!page) return <Unavailable />;
  return (
    <>
      {page.items.length ? (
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
      {page.total_pages > 1 && (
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
      {page.items.some((p) => p.id < 0) && (
        <p className="notice">
          Local catalog preview · Connect FastAPI to sign in and place real
          orders.
        </p>
      )}
    </>
  );
}
