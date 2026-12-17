import { notFound } from "next/navigation";
import { Back, Unavailable } from "@/components/common";
import { ProductInfo } from "@/features/store/catalog";
import { samples } from "@/lib/samples";
import { previewEnabled, read } from "@/lib/catalog";
export default async function Product({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^-?[1-9]\d{0,9}$/.test(id)) notFound();
  if (previewEnabled() && Number(id) < 0) {
    const demo = samples.find((item) => item.id === Number(id));
    if (!demo) notFound();
    return (
      <>
        <Back />
        <ProductInfo item={demo} />
        <p className="notice">Local catalog preview</p>
      </>
    );
  }
  if (Number(id) < 1) notFound();
  const res = await read("/products/" + id);
  if (res?.status === 404) notFound();
  if (!res?.ok) return <Unavailable />;
  return (
    <>
      <Back />
      <ProductInfo item={await res.json()} />
    </>
  );
}
