import { parseArgs } from "node:util";
import products from "../src/lib/catalog.json" with { type: "json" };

const STARTING_STOCK = 12;

async function main() {
  const { values } = parseArgs({ options: { storefront: { type: "string" } } });
  const storefront = values.storefront;
  const target = new URL(
    storefront ?? (process.env.API_ORIGIN || "http://127.0.0.1:8000"),
  );
  const loopback = ["127.0.0.1", "localhost", "[::1]"].includes(
    target.hostname,
  );
  if (
    !["https:", "http:"].includes(target.protocol) ||
    target.username ||
    target.password ||
    target.pathname !== "/" ||
    target.search ||
    target.hash
  ) {
    throw new Error("Use an origin such as https://your-store.up.railway.app.");
  }
  if (storefront ? !loopback && target.protocol !== "https:" : !loopback) {
    throw new Error("Use --storefront with the public HTTPS storefront URL.");
  }

  const email = process.env.ADMIN_EMAIL;
  const password = process.env.ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error(
      "Provide ADMIN_EMAIL and ADMIN_PASSWORD for a store admin.",
    );
  }
  const prefix = storefront ? "/api" : "";

  async function post(path, body, { token, cookie } = {}) {
    const headers = {
      "X-CSRF-Protection": "1",
      Origin: target.origin,
    };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (token) headers.Authorization = "Bearer " + token;
    if (cookie) headers.Cookie = cookie;
    try {
      return await fetch(target.origin + prefix + path, {
        method: "POST",
        redirect: "error",
        signal: AbortSignal.timeout(20_000),
        headers,
        body: JSON.stringify(body),
      });
    } catch {
      throw new Error(
        `No response from ${path}. Check the storefront URL and connection.`,
      );
    }
  }

  console.log(`Importing the starter catalog at ${target.origin}`);
  const login = await post("/auth/login", { email, password });
  if (!login.ok) {
    throw new Error(`Admin sign-in failed (HTTP ${login.status}).`);
  }
  const cookie = login.headers
    .getSetCookie()
    .find((value) => value.startsWith("refresh_session="))
    ?.split(";")[0];
  let added = 0;
  let skipped = 0;
  try {
    const { access_token: token } = await login.json();
    if (typeof token !== "string" || !token) {
      throw new Error("The storefront did not return an access token.");
    }
    for (const product of products.toReversed()) {
      const { sku } = product;
      const created = await post("/products", product, { token });
      const result = await created.json().catch(() => null);
      if (created.status === 409 && result?.error_code === "DUPLICATE_SKU") {
        skipped++;
        console.log(`Skipped existing SKU ${sku}`);
        continue;
      }
      if (!created.ok || !Number.isSafeInteger(result?.id)) {
        throw new Error(`Could not create ${sku} (HTTP ${created.status}).`);
      }
      const id = result.id;
      try {
        const stocked = await post(
          "/inventory",
          { product_id: id, available_quantity: STARTING_STOCK },
          { token },
        );
        if (!stocked.ok)
          throw new Error(`Stock request returned HTTP ${stocked.status}.`);
      } catch (error) {
        // Stock writes are additive. A lost response may still mean the write committed.
        throw new Error(
          `Created ${sku} (product #${id}). Check its stock in Store admin before adding units. ${error.message}`,
        );
      }
      added++;
      console.log(`Added ${sku} with ${STARTING_STOCK} units`);
    }
    console.log(`Done. ${added} added, ${skipped} already present.`);
  } finally {
    if (cookie) {
      try {
        const logout = await post("/auth/logout", undefined, { cookie });
        if (!logout.ok) console.warn("Could not close the import session.");
      } catch {
        console.warn("Could not close the import session.");
      }
    }
  }
}

try {
  await main();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
