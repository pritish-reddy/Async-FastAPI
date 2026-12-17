"use client";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import {
  Box,
  ChevronDown,
  Headphones,
  Camera,
  Heart,
  Keyboard,
  LayoutGrid,
  Minus,
  Plus,
  ShoppingBag,
  SlidersHorizontal,
  Speaker,
  Watch,
  X,
} from "lucide-react";
import { art, categories, href, money, stock, type Query } from "@/lib/store";
import type { Product, Summary } from "@/lib/types";
import { Modal } from "@/components/common";
import { useBasket } from "./basket";

const icons = [LayoutGrid, Headphones, Camera, Speaker, Watch, Keyboard];

export function Toolbar({ query }: { query: Query }) {
  const router = useRouter();
  const [filtering, setFiltering] = useState(false);
  const [error, setError] = useState("");
  const active = !!(query.min_price || query.max_price || query.in_stock);
  function apply(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(e.currentTarget)) as Query;
    if (
      fields.max_price &&
      Number(fields.min_price) > Number(fields.max_price)
    ) {
      setError("Minimum price must be below or equal to maximum price.");
      return;
    }
    router.push(href(query, fields));
    setFiltering(false);
  }
  return (
    <>
      <div className="toolbar">
        <div className="chips">
          {categories.map(([label, search], i) => {
            const Icon = icons[i];
            const selected = search === (query.search || "");
            return (
              <Link
                key={label}
                aria-current={selected ? "true" : undefined}
                href={href(query, { search })}
              >
                <Icon size={17} />
                {label}
              </Link>
            );
          })}
        </div>
        <div className="sort-tools">
          <button
            className={active ? "outline active-filter" : "outline"}
            onClick={() => {
              setError("");
              setFiltering(true);
            }}
          >
            <SlidersHorizontal size={17} />
            Filters
          </button>
          <label className="sort">
            <select
              aria-label="Sort products"
              value={query.sort || "newest"}
              onChange={(e) =>
                router.push(href(query, { sort: e.target.value }))
              }
            >
              <option value="newest">Newest</option>
              <option value="price_asc">Price low to high</option>
              <option value="price_desc">Price high to low</option>
            </select>
            <ChevronDown size={16} />
          </label>
        </div>
      </div>
      {(active || query.search || query.sort) && (
        <div className="tags">
          {query.search && (
            <Link href={href(query, { search: "" })}>
              “{query.search}” <X size={15} />
            </Link>
          )}
          {query.sort === "newest" && <b>New arrivals</b>}
          {query.min_price && <span>From {money(query.min_price)}</span>}
          {query.max_price && <span>Up to {money(query.max_price)}</span>}
          {query.in_stock && (
            <span>
              {query.in_stock === "true" ? "In stock" : "Out of stock"}
            </span>
          )}
          <Link className="text-button" href="/#products">
            Reset all
          </Link>
        </div>
      )}
      {filtering && (
        <Modal close={() => setFiltering(false)} title="Filter products">
          <form onSubmit={apply} className="stack">
            <div className="pair">
              {["min_price", "max_price"].map((field, i) => (
                <label key={field}>
                  {i ? "Maximum" : "Minimum"} price (₹)
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    max="9999999999.99"
                    name={field}
                    defaultValue={query[field]}
                  />
                </label>
              ))}
            </div>
            <label>
              Availability
              <select name="in_stock" defaultValue={query.in_stock ?? ""}>
                <option value="">Any availability</option>
                <option value="true">In stock</option>
                <option value="false">Out of stock</option>
              </select>
            </label>
            {error && <p role="alert">{error}</p>}
            <button className="primary">Apply filters</button>
            <button
              type="button"
              className="text-button"
              onClick={() => {
                setFiltering(false);
                router.push(
                  href(query, { min_price: "", max_price: "", in_stock: "" }),
                );
              }}
            >
              Clear filters
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
export function Photo({ product }: { product: Summary }) {
  const image = art(product);
  return (
    <div className={"photo " + (image ?? "generic")}>
      {image ? (
        <Image src={"/images/" + image + ".webp"} unoptimized alt="" fill />
      ) : (
        <Box strokeWidth={1} aria-label="No image available" />
      )}
    </div>
  );
}
function Save({ product }: { product: Summary }) {
  const { saved, toggle, ready } = useBasket();
  const selected = saved.includes(product.id);
  return (
    <button
      disabled={!ready}
      className="icon save"
      aria-label={(selected ? "Unsave " : "Save ") + product.name}
      aria-pressed={selected}
      onClick={() => toggle(product.id)}
    >
      <Heart size={19} fill={selected ? "currentColor" : "none"} />
    </button>
  );
}
export function Card({ item }: { item: Product }) {
  const { bag, add, ready } = useBasket();
  const [added, setAdded] = useState(false);
  const max = capacity(item, bag);
  return (
    <article className="card">
      <Link href={"/products/" + item.id} className="card-link">
        <Photo product={item} />
        {!stock(item) && <span className="badge">Out of stock</span>}
        <h3>{item.name}</h3>
        <p>{money(item.price)}</p>
      </Link>
      <Save product={item} />
      <button
        className="icon quick"
        aria-label={"Add " + item.name + " to bag"}
        disabled={!max || !ready}
        onClick={() => {
          add(item, 1);
          setAdded(true);
          setTimeout(() => setAdded(false), 1600);
        }}
      >
        <Plus size={19} />
      </button>
      {added && (
        <Link role="status" href="/bag" className="added">
          Added · View bag
        </Link>
      )}
    </article>
  );
}
function capacity(product: Product, bag: Record<string, number>) {
  if (!bag[product.id] && Object.keys(bag).length >= 50) return 0;
  return Math.max(0, Math.min(100, stock(product)) - (bag[product.id] || 0));
}
export function Stepper({
  value,
  max,
  change,
  disabled = false,
}: {
  value: number;
  max: number;
  change: (n: number) => void;
  disabled?: boolean;
}) {
  return (
    <div className="stepper">
      <button
        disabled={disabled || value <= 1}
        onClick={() => change(value - 1)}
        aria-label="Decrease quantity"
      >
        <Minus size={16} />
      </button>
      {value}
      <button
        disabled={disabled || value >= max}
        onClick={() => change(value + 1)}
        aria-label="Increase quantity"
      >
        <Plus size={16} />
      </button>
    </div>
  );
}
export function ProductInfo({ item }: { item: Product }) {
  const router = useRouter();
  const { ready, bag, add } = useBasket();
  const [quantity, setQuantity] = useState(1);
  const max = capacity(item, bag);
  const value = Math.min(quantity, max || 1);
  return (
    <div className="detail">
      <Photo product={item} />
      <div className="detail-text">
        <p className="eyebrow">{item.sku}</p>
        <h1>{item.name}</h1>
        <h2>{money(item.price)}</h2>
        <p>{item.description}</p>
        <b>{stock(item) ? stock(item) + " in stock" : "Out of stock"}</b>
        <div className="buy">
          <Stepper
            value={value}
            change={setQuantity}
            max={max}
            disabled={!max}
          />
          <button
            className="primary"
            disabled={!ready || !max}
            onClick={() => {
              add(item, value);
              router.push("/bag");
            }}
          >
            <ShoppingBag size={19} />
            Add to bag
          </button>
          <Save product={item} />
        </div>
        {!!stock(item) && !max && (
          <p>
            Bag limit reached.{" "}
            <Link className="text-button" href="/bag">
              Review bag
            </Link>
          </p>
        )}
        {item.id > 0 && (
          <Link className="text-button" href={"/orders?product_id=" + item.id}>
            See past orders for this product
          </Link>
        )}
      </div>
    </div>
  );
}
