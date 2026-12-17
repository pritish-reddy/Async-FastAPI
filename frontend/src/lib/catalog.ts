import { backend } from "./backend";
import { samples } from "./samples";
import type { Catalog } from "./types";
import { categories, stock, type Query } from "./store";

export const limit = 12;
export const CATALOG_TAG = "public-catalog";
export function filters(params: Record<string, string | string[] | undefined>) {
  const query: Query = {};
  for (const [key, value] of Object.entries(params)) {
    if (typeof value !== "string" || !value) continue;
    if (key === "search") query.search = value.trim().slice(0, 200);
    if (key === "sort" && ["price_asc", "price_desc", "newest"].includes(value))
      query.sort = value;
    if (key === "page" && /^[1-9]\d{0,7}$/.test(value)) query.page = value;
    if (key === "in_stock" && ["true", "false"].includes(value))
      query.in_stock = value;
    if (
      ["min_price", "max_price"].includes(key) &&
      /^\d{1,10}(\.\d{1,2})?$/.test(value)
    )
      query[key] = value;
  }
  return query;
}
export function previewEnabled() {
  return process.env.NODE_ENV === "development" && !process.env.API_ORIGIN;
}
function preview(q: Query): Catalog {
  const items = samples.filter(
    (p) =>
      p.name.toLowerCase().includes(q.search?.toLowerCase() || "") &&
      (!q.min_price || Number(p.price) >= Number(q.min_price)) &&
      (!q.max_price || Number(p.price) <= Number(q.max_price)) &&
      (!q.in_stock || stock(p) > 0 === (q.in_stock === "true")),
  );
  if (q.sort?.startsWith("price"))
    items.sort(
      (a, b) =>
        (Number(a.price) - Number(b.price)) *
        (q.sort === "price_desc" ? -1 : 1),
    );
  return { items, total: items.length, page: 1, total_pages: 1, limit };
}
export async function read(path: string, cacheCatalog = false) {
  return fetch(backend() + path, {
    ...(cacheCatalog
      ? { next: { revalidate: 15, tags: [CATALOG_TAG] } }
      : { cache: "no-store" }),
    signal: AbortSignal.timeout(6000),
    redirect: "error",
  }).catch(() => null);
}
export async function catalogPage(q: Query): Promise<Catalog | null> {
  const { page, sort, search, ...filters } = q;
  // Cache a bounded set of first-page views, including category shortcuts.
  const cacheCatalog =
    (!page || page === "1") &&
    (!search || categories.some(([, term]) => term === search)) &&
    Object.keys(filters).length === 0;
  const params = new URLSearchParams({ ...q, limit: String(limit) });
  if (page === "1") params.delete("page");
  if (sort === "newest") params.delete("sort");
  params.sort();
  const res = await read("/products?" + params, cacheCatalog);
  if (!res && previewEnabled()) return preview(q);
  if (!res?.ok) return null;
  return res.json();
}
