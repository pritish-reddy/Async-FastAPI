"use client";
import { useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Modal } from "@/components/common";
import { useSession } from "@/features/auth/session";
import { useResource } from "@/features/auth/use-resource";
import { Photo } from "@/features/store/catalog";
import { message, money, stock } from "@/lib/store";
import type { Catalog, Product, Sales, Stock } from "@/lib/types";

function day(offset: number) {
  return new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);
}
function period() {
  return { start_date: day(-29), end_date: day(1), top_n: "5" };
}
export function Dashboard() {
  const [range, setRange] = useState(period);
  const [tab, setTab] = useState("Sales");
  const { data, error, reload } = useResource<Sales>(
    "/admin/analytics/sales?" + new URLSearchParams(range),
  );
  if (error)
    return (
      <section className="notice">
        <h2>Admin access</h2>
        <p role="alert">{error}</p>
        <div className="pagination">
          <Link className="secondary" href="/account">
            My account
          </Link>
          <button
            className="primary"
            onClick={() => {
              setRange(period());
              reload();
            }}
          >
            Retry
          </button>
        </div>
      </section>
    );
  return (
    <>
      <div className="page-head">
        <h1>Store admin</h1>
      </div>
      <div className="tabs">
        {["Sales", "Products", "Inventory"].map((name) => (
          <button
            key={name}
            onClick={() => setTab(name)}
            aria-pressed={name === tab}
          >
            {name}
          </button>
        ))}
      </div>
      {!data ? (
        <p role="status">Checking sales access…</p>
      ) : tab === "Products" ? (
        <Products />
      ) : tab === "Inventory" ? (
        <Inventory />
      ) : (
        <Report data={data} range={range} update={setRange} />
      )}
    </>
  );
}

function Report({
  data,
  range,
  update,
}: {
  data: Sales;
  range: ReturnType<typeof period>;
  update: (q: ReturnType<typeof period>) => void;
}) {
  const [error, setError] = useState("");
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = Object.fromEntries(
      new FormData(e.currentTarget),
    ) as ReturnType<typeof period>;
    const days =
      (Date.parse(fields.end_date) - Date.parse(fields.start_date)) / 86400000;
    if (days < 1 || days > 366) {
      setError("Choose between 1 and 366 days.");
      return;
    }
    setError("");
    update(fields);
  }
  return (
    <>
      <h2>Sales overview</h2>
      <form className="compact" onSubmit={submit}>
        <label className="field">
          From (UTC)
          <input
            type="date"
            required
            name="start_date"
            defaultValue={range.start_date}
          />
        </label>
        <label className="field">
          Until (exclusive)
          <input
            type="date"
            required
            name="end_date"
            defaultValue={range.end_date}
          />
        </label>
        <label className="field">
          Top products
          <input
            required
            type="number"
            min="1"
            max="100"
            name="top_n"
            defaultValue={range.top_n}
          />
        </label>
        <button className="primary">Run report</button>
      </form>
      {error && <p role="alert">{error}</p>}
      <p>
        Includes paid, processing, shipped and delivered orders at their
        purchase prices.
      </p>
      <div className="metrics">
        <div>
          <small>Revenue</small>
          {money(data.sales_revenue)}
        </div>
        <div>
          <small>Orders</small>
          {data.total_orders}
        </div>
        <div>
          <small>Average order</small>
          {money(data.average_order_value)}
        </div>
        <div>
          <small>Units sold</small>
          {data.units_sold}
        </div>
      </div>
      <h2>Best sellers</h2>
      {data.best_selling_products.length ? (
        data.best_selling_products.map((row) => (
          <div key={row.product_id} className="data-row">
            <b>#{row.rank}</b>
            <div className="line-text">{row.name}</div>
            <b>{row.units_sold} units</b>
          </div>
        ))
      ) : (
        <p className="notice">No qualifying sales in this period.</p>
      )}
    </>
  );
}
function Pages({
  page,
  setPage,
  next,
}: {
  page: number;
  setPage: (p: number) => void;
  next: boolean;
}) {
  return (
    <div className="pagination">
      <button
        disabled={page === 1}
        className="secondary"
        onClick={() => setPage(page - 1)}
      >
        Previous
      </button>
      {page}
      <button
        className="secondary"
        disabled={!next}
        onClick={() => setPage(page + 1)}
      >
        Next
      </button>
    </div>
  );
}
type Action =
  | { kind: "Add product" }
  | { kind: "Edit product" | "Archive product" | "Restock"; product: Product };
function Products() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [action, setAction] = useState<Action | null>(null);
  const [success, setSuccess] = useState("");
  const { data, error, reload } = useResource<Catalog>(
    "/products?" +
      new URLSearchParams({ page: String(page), limit: "10", search }),
  );
  return (
    <>
      <div className="between">
        <h2>Products</h2>
        <button
          className="primary"
          onClick={() => setAction({ kind: "Add product" })}
        >
          <Plus size={18} />
          Add product
        </button>
      </div>
      <form
        className="compact"
        onSubmit={(e) => {
          e.preventDefault();
          setSearch(String(new FormData(e.currentTarget).get("search")).trim());
          setPage(1);
        }}
      >
        <label className="field">
          Find by name
          <input
            key={search}
            defaultValue={search}
            name="search"
            type="search"
            maxLength={200}
          />
        </label>
        <button className="secondary">Search</button>
      </form>
      {success && (
        <p className="success" role="status">
          {success}
        </p>
      )}
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p>Loading products…</p>
      ) : (
        <>
          {!data.items.length && (
            <p className="notice">No matching products.</p>
          )}
          {data.items.map((product) => (
            <div className="data-row" key={product.id}>
              <Photo product={product} />
              <div className="line-text">
                <b>{product.name}</b>
                <p>
                  #{product.id} · {product.sku}
                </p>
                <p>
                  {money(product.price)} · {stock(product)} in stock
                </p>
              </div>
              <button
                className="secondary"
                onClick={() => setAction({ kind: "Restock", product })}
              >
                Restock
              </button>
              <button
                className="secondary"
                onClick={() => setAction({ kind: "Edit product", product })}
              >
                Edit
              </button>
              <button
                className="icon"
                aria-label={"Archive " + product.name}
                onClick={() => setAction({ kind: "Archive product", product })}
              >
                <Trash2 size={19} />
              </button>
            </div>
          ))}
          <Pages page={page} setPage={setPage} next={page < data.total_pages} />
        </>
      )}
      {action && (
        <Edit
          action={action}
          close={() => setAction(null)}
          done={(text) => {
            setSuccess(text);
            if (action.kind === "Add product") {
              setSearch("");
              setPage(1);
            }
            reload();
            setAction(null);
          }}
        />
      )}
    </>
  );
}
function Edit({
  action,
  close,
  done,
}: {
  action: Action;
  close: () => void;
  done: (text: string) => void;
}) {
  const { api } = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const p = action.kind !== "Add product" ? action.product : null;
  const current = p ? stock(p) : 0;
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    const form = new FormData(e.currentTarget);
    const value = (key: string) => String(form.get(key) ?? "").trim();
    try {
      let text = "";
      if (action.kind === "Archive product") {
        await api("/products/" + action.product.id, "DELETE");
        text = "Product archived.";
      } else if (action.kind === "Restock") {
        const result = await api<Stock>("/inventory", "POST", {
          product_id: action.product.id,
          available_quantity: Number(value("quantity")),
        });
        text = result.available_quantity + " units now in stock.";
      } else {
        const payload = {
          name: value("name"),
          sku: value("sku"),
          description: value("description") || null,
          price: value("price"),
        };
        if (p) {
          const changes = Object.fromEntries(
            Object.entries(payload).filter(
              ([key, v]) => p[key as keyof typeof payload] !== v,
            ),
          );
          await api("/products/" + p.id, "PATCH", changes);
          text = "Product updated.";
        } else {
          await api("/products", "POST", payload);
          text = "Product created. Restock it to start selling.";
        }
      }
      router.refresh();
      done(text);
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }
  return (
    <Modal
      title={action.kind}
      close={() => {
        if (!busy) close();
      }}
    >
      <form className="stack" onSubmit={submit}>
        {action.kind === "Archive product" ? (
          <p>
            Remove {p?.name} from the shop? The SKU stays reserved and existing
            orders keep their history. This can’t be undone here.
          </p>
        ) : action.kind === "Restock" ? (
          <>
            <p>
              {p?.name} · {current} currently in stock
            </p>
            <label>
              Units to add
              <input
                required
                type="number"
                name="quantity"
                min={1}
                max={2147483647 - current}
              />
            </label>
          </>
        ) : (
          <>
            <label>
              Product name
              <input
                required
                name="name"
                minLength={3}
                maxLength={200}
                defaultValue={p?.name}
              />
            </label>
            <label>
              SKU
              <input
                required
                name="sku"
                minLength={3}
                maxLength={50}
                defaultValue={p?.sku}
              />
            </label>
            <label>
              Price (₹)
              <input
                required
                name="price"
                type="number"
                min="0.01"
                step="0.01"
                max="9999999999.99"
                defaultValue={p?.price}
              />
            </label>
            <label>
              Description (optional)
              <textarea
                name="description"
                minLength={3}
                maxLength={200}
                defaultValue={p?.description ?? ""}
              />
            </label>
          </>
        )}
        {error && <p role="alert">{error}</p>}
        <button
          disabled={busy}
          className={
            action.kind === "Archive product" ? "primary danger" : "primary"
          }
        >
          {busy
            ? "Saving…"
            : action.kind === "Edit product"
              ? "Save changes"
              : action.kind}
        </button>
      </form>
    </Modal>
  );
}
function Inventory() {
  const [page, setPage] = useState(1);
  const [id, setId] = useState("");
  const { data, error, reload } = useResource<Stock[] | Stock>(
    id ? "/inventory/" + id : "/inventory?limit=11&offset=" + (page - 1) * 10,
  );
  const rows = Array.isArray(data) ? data : data ? [data] : [];
  return (
    <>
      <h2>Stock by product ID</h2>
      <form
        className="compact"
        onSubmit={(e) => {
          e.preventDefault();
          setId(String(new FormData(e.currentTarget).get("id")));
          setPage(1);
          reload();
        }}
      >
        <label className="field">
          Product ID
          <input
            type="number"
            min="1"
            max="2147483647"
            name="id"
            placeholder="All products"
          />
        </label>
        <button className="secondary">Look up</button>
      </form>
      <p>
        The inventory list includes archived IDs. Use Products to restock an
        active item.
      </p>
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p>Loading stock…</p>
      ) : !rows.length ? (
        <p className="notice">No inventory records.</p>
      ) : (
        rows.slice(0, 10).map((row) => (
          <div className="data-row" key={row.product_id}>
            <div className="line-text">Product #{row.product_id}</div>
            <b>{row.available_quantity} units</b>
          </div>
        ))
      )}
      {!id && <Pages page={page} setPage={setPage} next={rows.length > 10} />}
    </>
  );
}
