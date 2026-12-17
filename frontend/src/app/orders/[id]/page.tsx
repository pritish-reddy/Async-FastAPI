import { notFound } from "next/navigation";
import { Protected } from "@/features/auth/account";
import { Receipt } from "@/features/orders/orders";
export default async function Order({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^[1-9]\d{0,9}$/.test(id)) notFound();
  return (
    <Protected hint="Sign in to see this order.">
      <Receipt id={id} />
    </Protected>
  );
}
