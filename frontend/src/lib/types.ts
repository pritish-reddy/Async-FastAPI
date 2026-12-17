// Money stays in the decimal string representation returned by FastAPI.
export type Summary = { id: number; sku: string; name: string };
export type Product = Summary & {
  price: string;
  description: string | null;
  created_at: string;
  is_active: boolean;
  inventory: { stock: number } | null;
};
export type Catalog = {
  items: Product[];
  page: number;
  limit: number;
  total: number;
  total_pages: number;
};
export type User = {
  id: number;
  email: string;
  created_at: string;
  is_active: boolean;
};
export type Token = { access_token: string; expires_in: number };
export type Order = {
  id: number;
  status: string;
  total_amount: string;
  created_at: string;
  user_id: number;
};
export type Detail = Order & {
  items: {
    product: Summary;
    product_id: number;
    quantity: number;
    unit_price: string;
  }[];
};
export type History = {
  items: Detail[];
  has_more: boolean;
  next_cursor: string | null;
};
export type Sales = {
  sales_revenue: string;
  total_orders: number;
  average_order_value: string;
  units_sold: number;
  best_selling_products: {
    product_id: number;
    name: string;
    units_sold: number;
    rank: number;
  }[];
};
export type Stock = { product_id: number; available_quantity: number };
