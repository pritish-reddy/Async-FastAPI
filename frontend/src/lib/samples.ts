import fixtures from "./catalog.json";
import type { Product } from "./types";
// Negative IDs keep development samples separate from real inventory.
export const samples: Product[] = fixtures.map((item, index) => ({
  ...item,
  id: -(index + 1),
  is_active: true,
  created_at: "",
  inventory: { stock: 12 },
}));
