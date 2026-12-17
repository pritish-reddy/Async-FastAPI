"use client";
import Link from "next/link";
import { useState } from "react";
import { ChevronRight, ArrowLeft } from "lucide-react";
import { Photo } from "@/features/store/catalog";
import { Empty } from "@/components/common";
import { useResource } from "@/features/auth/use-resource";
import { date, money, minor } from "@/lib/store";
import type { History, Detail } from "@/lib/types";

export function Orders({ filter }: { filter?: string }) {
  const [cursors, setCursors] = useState<string[]>([]);
  const params = new URLSearchParams({ limit: "8" });
  if (filter) params.set("product_id", filter);
  if (cursors.length) params.set("cursor", cursors.at(-1)!);
  const { data, error } = useResource<History>("/orders?" + params);
  return (
    <>
      <div className="page-head between">
        <h1>My orders</h1>
        {filter && (
          <Link className="text-button" href="/orders">
            Clear product #{filter}
          </Link>
        )}
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p role="status">Loading orders…</p>
      ) : !data.items.length ? (
        <Empty
          title="No orders yet"
          text={
            filter
              ? "No orders contain this product."
              : "Placed orders will appear here."
          }
        />
      ) : (
        <>
          {data.items.map((o) => (
            <Link href={"/orders/" + o.id} className="order-row" key={o.id}>
              <div>
                <h3>Order #{o.id}</h3>
                <p>{date(o.created_at)}</p>
              </div>
              <div className="thumbs">
                {o.items.slice(0, 3).map((i) => (
                  <Photo product={i.product} key={i.product_id} />
                ))}
              </div>
              <span className="status">{o.status}</span>
              <b>{money(o.total_amount)}</b>
              <ChevronRight size={18} />
            </Link>
          ))}
          <div className="pagination">
            {!!cursors.length && (
              <button
                className="secondary"
                onClick={() => setCursors(cursors.slice(0, -1))}
              >
                Newer orders
              </button>
            )}
            {data.next_cursor && (
              <button
                className="secondary"
                onClick={() => setCursors([...cursors, data.next_cursor!])}
              >
                Older orders
              </button>
            )}
          </div>
        </>
      )}
    </>
  );
}
export function Receipt({ id }: { id: string }) {
  const { data, error } = useResource<Detail>("/orders/" + id);
  if (error) return <Empty title="Order unavailable" text={error} />;
  if (!data)
    return (
      <p className="notice" role="status">
        Loading order…
      </p>
    );
  return (
    <>
      <Link className="back" href="/orders">
        <ArrowLeft size={17} /> My orders
      </Link>
      <div className="page-head between">
        <h1>Order #{data.id}</h1>
        <span className="status">{data.status}</span>
      </div>
      <div className="columns receipt">
        <div>
          {data.items.map((i) => (
            <div className="line" key={i.product_id}>
              <Photo product={i.product} />
              <div className="line-text">
                <h3>{i.product.name}</h3>
                <p>
                  {i.quantity} × {money(i.unit_price)}
                </p>
                <Link
                  className="text-button"
                  href={"/orders?product_id=" + i.product_id}
                >
                  Orders with this item
                </Link>
              </div>
              <b>{money(minor(i.unit_price) * i.quantity)}</b>
            </div>
          ))}
        </div>
        <div className="sheet summary">
          <p>Ordered {date(data.created_at)}</p>
          <div className="between">
            <b>Order total</b>
            <b>{money(data.total_amount)}</b>
          </div>
          <small>Prices shown are from the time of purchase.</small>
        </div>
      </div>
    </>
  );
}
