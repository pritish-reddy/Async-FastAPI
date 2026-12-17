import type { Product, Summary } from "./types";
import images from "./images.json";

export const categories = [
  ["All products", ""],
  ["Headphones", "headphone"],
  ["Cameras", "camera"],
  ["Speakers", "speaker"],
  ["Watches", "watch"],
  ["Keyboards", "keyboard"],
] as const;
export const stock = (item: Product) => item.inventory?.stock ?? 0;
export const art = (product: Summary) => {
  if (Object.hasOwn(images, product.sku)) {
    return images[product.sku as keyof typeof images];
  }
  // Older Desk Lamp records may use a different SKU.
  return product.name.trim().toLowerCase() === "desk lamp" ? "desk-lamp" : null;
};
export const date = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
export function minor(value: string) {
  const [units, fraction = ""] = value.split(".");
  return Number(units) * 100 + Number(fraction.padEnd(2, "0").slice(0, 2));
}
export function money(amount: string | number) {
  const value = typeof amount === "number" ? amount / 100 : Number(amount);
  return value.toLocaleString("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
    maximumFractionDigits: 2,
  });
}
export function message(e: unknown) {
  return e instanceof Error
    ? e.message
    : "Something went wrong. Please try again.";
}
export type Query = Record<string, string>;
export function href(params: Query, edits: Query = {}) {
  const next = new URLSearchParams({ ...params, page: "", ...edits });
  for (const key of Array.from(next.keys()))
    if (!next.get(key)) next.delete(key);
  const search = next.toString();
  return (search ? "/?" + search : "/") + "#products";
}
