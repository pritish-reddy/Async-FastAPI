import { Protected } from "@/features/auth/account";
import { Orders } from "@/features/orders/orders";
export default async function History({
  searchParams,
}: {
  searchParams: Promise<{ product_id?: string }>;
}) {
  const { product_id } = await searchParams;
  const filter =
    typeof product_id === "string" && /^[1-9]\d*$/.test(product_id)
      ? product_id
      : undefined;
  return (
    <Protected hint="Sign in to view your order history.">
      <Orders key={filter} filter={filter} />
    </Protected>
  );
}
