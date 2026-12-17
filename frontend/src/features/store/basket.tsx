"use client";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import type { Product } from "@/lib/types";
import { stock } from "@/lib/store";

type Basket = { saved: number[]; bag: Record<string, number> };
type Actions = {
  ready: boolean;
  toggle: (id: number) => void;
  change: (id: number, amount: number) => void;
  add: (product: Product, amount: number) => void;
  clear: () => void;
};
const empty: Basket = { saved: [], bag: {} };
const Context = createContext<(Basket & Actions) | null>(null);
export function useBasket() {
  return useContext(Context)!;
}
const key = "forma-shopping-v1";
function readStorage(): Basket {
  try {
    const { saved, bag } = JSON.parse(localStorage.getItem(key) || "{}");
    const ids: number[] = Array.isArray(saved)
      ? Array.from(new Set<number>(saved.filter(Number.isSafeInteger))).slice(
          0,
          100,
        )
      : [];
    const entries = Object.entries<number>(bag ?? {}).filter(
      ([id, n]) =>
        /^-?\d+$/.test(id) && Number.isSafeInteger(n) && n > 0 && n <= 100,
    );
    return { saved: ids, bag: Object.fromEntries(entries.slice(0, 50)) };
  } catch {
    return empty;
  }
}
export function BasketProvider({ children }: { children: ReactNode }) {
  const [value, setValue] = useState<Basket | null>(null);
  useEffect(() => {
    const sync = () => setValue(readStorage());
    const listen = (e: StorageEvent) => {
      if (e.key === key) sync();
    };
    sync();
    window.addEventListener("storage", listen);
    return () => window.removeEventListener("storage", listen);
  }, []);
  const { saved, bag } = value ?? empty;
  function persist(next: Basket) {
    setValue(next);
    try {
      localStorage.setItem(key, JSON.stringify(next));
    } catch {
      /* Keep in-memory shopping available in private browsing. */
    }
  }
  function toggle(id: number) {
    persist({
      bag,
      saved: saved.includes(id)
        ? saved.filter((n) => n !== id)
        : [id, ...saved].slice(0, 100),
    });
  }
  function change(id: number, amount: number) {
    const next = { ...bag };
    if (amount > 0) next[id] = Math.min(100, amount);
    else delete next[id];
    persist({ saved, bag: next });
  }
  function add(product: Product, amount: number) {
    const total = (bag[product.id] ?? 0) + amount;
    if (total > Math.min(100, stock(product))) return;
    if (!bag[product.id] && Object.keys(bag).length >= 50) return;
    change(product.id, total);
  }
  return (
    <Context.Provider
      value={{
        saved,
        bag,
        ready: !!value,
        toggle,
        change,
        add,
        clear: () => persist({ saved, bag: {} }),
      }}
    >
      {children}
    </Context.Provider>
  );
}
