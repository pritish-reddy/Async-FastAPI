import products from "../src/lib/catalog.json" with { type: "json" };
const origin = new URL(process.env.API_ORIGIN || "http://127.0.0.1:8000");
if (!["127.0.0.1", "localhost", "[::1]"].includes(origin.hostname))
  throw Error("Only run this seed against a local API.");
const email = process.env.ADMIN_EMAIL,
  password = process.env.ADMIN_PASSWORD;
if (!email || !password)
  throw Error("Provide a local ADMIN_EMAIL and ADMIN_PASSWORD.");
let token;
async function post(path, body) {
  const res = await fetch(new URL(path, origin), {
    method: "POST",
    redirect: "error",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Protection": "1",
      Origin: origin.origin,
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok && !(res.status === 409 && data.error_code === "DUPLICATE_SKU"))
    throw Error(
      "Request failed at " +
        path +
        " (" +
        res.status +
        "). Check your local admin and catalog.",
    );
  return res.ok ? data : null;
}
token = (await post("/auth/login", { email, password })).access_token;
for (const product of products.toReversed()) {
  const created = await post("/products", product);
  if (!created) {
    console.log("Skipped existing SKU", product.sku);
    continue;
  }
  await post("/inventory", { product_id: created.id, available_quantity: 12 });
  console.log("Added", product.sku);
}
