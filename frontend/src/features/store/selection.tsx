"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { Trash2, ArrowRight, CheckCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useSession } from "@/features/auth/session";
import { SignIn } from "@/features/auth/account";
import { Empty, Back, Unavailable, Modal } from "@/components/common";
import { request, ApiError } from "@/lib/client";
import { message, money, minor, stock } from "@/lib/store";
import type { Order, Product } from "@/lib/types";
import { Card, Photo, Stepper } from "./catalog";
import { useBasket } from "./basket";
import { samples } from "@/lib/samples";

async function lookup(id: number) {
  if (id < 0)
    return process.env.NODE_ENV === "development"
      ? (samples.find((p) => p.id === id) ?? null)
      : null;
  try {
    return await request<Product>("/products/" + id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}

export function Selection({ savedOnly = false }: { savedOnly?: boolean }) {
  const { saved, bag, ready, toggle, change } = useBasket();
  const [version, reload] = useState(0);
  const ids = savedOnly ? saved : Object.keys(bag).map(Number);
  const key = ids.join(",");
  const [result, setResult] = useState<{
    key: string;
    version: number;
    items: (Product | null)[] | null;
  }>();
  useEffect(() => {
    if (!key) return;
    let active = true;
    async function load() {
      const ids = key.split(",").map(Number);
      const items: (Product | null)[] = [];
      try {
        for (let i = 0; i < ids.length && active; i += 5)
          items.push(...(await Promise.all(ids.slice(i, i + 5).map(lookup))));
        if (active) setResult({ key, version, items });
      } catch {
        if (active) setResult({ key, version, items: null });
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [key, version]);
  const [placed, setPlaced] = useState<Order | null>(null);
  if (placed)
    return (
      <div className="notice">
        <CheckCircle size={44} />
        <h1>Order received</h1>
        <p>
          Order #{placed.id} · {money(placed.total_amount)} · {placed.status}
        </p>
        <Link href={"/orders/" + placed.id} className="primary">
          View order <ArrowRight />
        </Link>
        <div>
          <Back />
        </div>
      </div>
    );
  if (!ready || (key && (result?.key !== key || result.version !== version)))
    return (
      <p className="notice" role="status">
        Checking availability…
      </p>
    );
  if (!ids.length)
    return (
      <Empty
        title={savedOnly ? "No saved items yet" : "Your bag is empty"}
        text={
          savedOnly
            ? "Select the heart on any product to save it on this device."
            : "Explore the collection to find something you like."
        }
      />
    );
  if (!result?.items) return <Unavailable />;
  const items = result.items;
  const products = items.filter((p): p is Product => !!p);
  return (
    <>
      <div className="page-head between">
        <h1>{savedOnly ? "Saved items" : "Shopping bag"}</h1>
        <Back />
      </div>
      {items.map((item, i) =>
        item ? null : (
          <div key={ids[i]} className="line">
            Product #{ids[i]} is no longer available.{" "}
            <button
              className="text-button"
              onClick={() => (savedOnly ? toggle(ids[i]) : change(ids[i], 0))}
            >
              Remove
            </button>
          </div>
        ),
      )}
      {savedOnly ? (
        <div className="grid">
          {products.map((p) => (
            <Card item={p} key={p.id} />
          ))}
        </div>
      ) : (
        <Checkout
          products={products}
          missing={products.length !== ids.length}
          placed={setPlaced}
          refresh={() => reload(version + 1)}
        />
      )}
    </>
  );
}

function Checkout({
  products,
  missing,
  placed,
  refresh,
}: {
  products: Product[];
  missing: boolean;
  placed: (order: Order) => void;
  refresh: () => void;
}) {
  const { user, api, loading } = useSession();
  const { bag, change, clear } = useBasket();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const [signingIn, setSigningIn] = useState(false);
  const router = useRouter();
  const total = products.reduce(
    (sum, p) => sum + minor(p.price) * bag[p.id],
    0,
  );
  const preview = products.some((p) => p.id < 0);
  const invalid =
    preview ||
    missing ||
    products.some((p) => bag[p.id] > stock(p)) ||
    total > 999999999999;
  async function checkout() {
    if (!user) {
      setSigningIn(true);
      return;
    }
    if (busy || invalid || uncertain) return;
    setBusy(true);
    setError("");
    try {
      const items = products.map((p) => ({
        product_id: p.id,
        quantity: bag[p.id],
      }));
      const order = await api<Order>("/orders/" + user.id, "POST", { items });
      placed(order);
      clear();
      router.refresh();
    } catch (e) {
      if (!(e instanceof ApiError) || e.status >= 500) {
        setUncertain(true);
        setError(
          "We lost the order confirmation. Check your orders before trying again.",
        );
      } else setError(message(e));
      setBusy(false);
    }
  }
  return (
    <div className="columns">
      <div>
        {products.map((p) => (
          <div key={p.id} className="line">
            <Photo product={p} />
            <div className="line-text">
              <Link href={"/products/" + p.id}>
                <h3>{p.name}</h3>
              </Link>
              <p>{money(p.price)} each</p>
              {bag[p.id] > stock(p) && (
                <p role="alert">Only {stock(p)} available</p>
              )}
              <Stepper
                value={bag[p.id]}
                max={Math.min(stock(p), 100)}
                change={(n) => change(p.id, n)}
                disabled={busy}
              />
            </div>
            <b>{money(minor(p.price) * bag[p.id])}</b>
            <button
              className="icon"
              aria-label={"Remove " + p.name}
              disabled={busy}
              onClick={() => change(p.id, 0)}
            >
              <Trash2 size={18} />
            </button>
          </div>
        ))}
      </div>
      <div>
        <aside className="sheet summary">
          <h2>Order summary</h2>
          <div className="between">
            <span>Subtotal</span>
            <b>{money(total)}</b>
          </div>
          {preview ? (
            <p>
              Preview products can’t be ordered. Connect the local API and add
              live products to your bag.
            </p>
          ) : (
            <p>
              The store confirms current prices and stock when you place the
              order. Orders start as pending. No payment is collected.
            </p>
          )}
          {total > 999999999999 && (
            <p role="alert">
              Order exceeds the maximum total of {money("9999999999.99")}.
            </p>
          )}
          {error && <p role="alert">{error}</p>}
          {uncertain ? (
            <Link href="/orders" className="primary">
              Check my orders
            </Link>
          ) : (
            <button
              className="primary"
              disabled={loading || busy || invalid || (!user && signingIn)}
              onClick={checkout}
            >
              {busy
                ? "Placing order…"
                : user
                  ? "Place order"
                  : "Sign in to checkout"}
              <ArrowRight size={19} />
            </button>
          )}
          {error && !uncertain && (
            <button className="text-button" onClick={refresh}>
              Refresh bag
            </button>
          )}
        </aside>
        {!user && signingIn && (
          <Modal title="Checkout" close={() => setSigningIn(false)}>
            <SignIn hint="Sign in to finish your order." />
          </Modal>
        )}
      </div>
    </div>
  );
}
