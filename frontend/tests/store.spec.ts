import { expect, test, type Page } from "@playwright/test";
import { execFile } from "node:child_process";
import { randomUUID } from "node:crypto";
import { promisify } from "node:util";

async function signIn(page: Page, admin = false) {
  if (!admin)
    await page
      .getByRole("button", { name: "New to Forma? Create account" })
      .click();
  await page
    .getByLabel("Email address")
    .fill(admin ? process.env.ADMIN_EMAIL! : randomUUID() + "@example.com");
  await page
    .locator("input[name=password]")
    .fill(admin ? process.env.ADMIN_PASSWORD! : randomUUID());
  await page
    .getByRole("button", {
      name: admin ? "Sign in" : "Create account",
      exact: true,
    })
    .click();
}
test("real catalog, featured products, price filters and saved items", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("article")).toHaveCount(10);
  await page.getByRole("button", { name: "Next slide" }).click();
  await page.getByRole("link", { name: "Shop now" }).click();
  await expect(
    page.getByRole("heading", { name: "Focus X1 Camera" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Save Focus X1 Camera" }).click();
  await page.getByLabel("Saved items").click();
  await expect(page).toHaveURL(/\/saved$/);
  await page.reload();
  await expect(page.getByRole("article")).toHaveCount(1);
  await page.getByRole("button", { name: "Unsave Focus X1 Camera" }).click();
  await expect(page.getByText("No saved items yet")).toBeVisible();
  await page.getByRole("link", { name: "Back to shop" }).click();
  await page.getByRole("link", { name: "Speakers", exact: true }).click();
  await expect(page.getByRole("article")).toHaveCount(2);
  await page.getByLabel("Sort products").selectOption("price_desc");
  await expect(page.getByRole("article").first()).toContainText("Analog Home");
  await page.getByRole("button", { name: "Filters" }).click();
  await page.getByLabel("Maximum price").fill("5000");
  await page.getByText("Apply filters").click();
  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(page.getByRole("article")).toContainText("Pop Mini");
  await page.evaluate(() => {
    document.documentElement.dataset.storefrontTest = "same-document";
  });
  await page.getByLabel("Search products").fill("xyzabc");
  await page.getByLabel("Search products").press("Enter");
  await expect(page.getByText("No products found")).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute(
    "data-storefront-test",
    "same-document",
  );
});
test("registration, multi-item checkout, refresh rotation, history, permissions and logout", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Add Studio Pro Headphones to bag" })
    .click();
  await page
    .getByRole("button", { name: "Add Pop Mini Speaker to bag" })
    .click();
  await page.getByLabel("Shopping bag, 2 items").click();
  await page.getByLabel("Increase quantity").first().click();
  await page.getByText("Sign in to checkout").click();
  await signIn(page);
  await expect(page.getByRole("button", { name: "Place order" })).toBeEnabled();
  const before = (await context.cookies()).find(
    (c) => c.name === "refresh_session",
  )!;
  expect(before).toMatchObject({
    path: "/api/auth",
    httpOnly: true,
    sameSite: "Strict",
  });
  await page.getByRole("button", { name: "Place order" }).click();
  await expect(page.getByText("Order received")).toBeVisible();
  await page.getByText("View order").click();
  await expect(page.locator(".receipt .line")).toHaveCount(2);
  await expect(page).toHaveURL(/\/orders\/\d+$/);
  const detail = page.url();
  await page.reload();
  await expect(page.locator(".receipt .line")).toHaveCount(2);
  const rotated = (await context.cookies()).find(
    (c) => c.name === "refresh_session",
  )!;
  expect(rotated.value === before.value).toBe(false);
  await page.getByText("Orders with this item").first().click();
  await expect(page.locator(".order-row")).toHaveCount(1);
  await page.getByRole("link", { name: "Store admin" }).click();
  await expect(page.locator("main").getByRole("alert")).toContainText(
    "Administrator access",
  );
  await page.locator("header").getByLabel("Account").click();
  await page.getByText("Sign out").click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(
    (await context.cookies()).some((c) => c.name === "refresh_session"),
  ).toBe(false);
  await page.goto(detail);
  await signIn(page);
  await expect(page.getByText("Order unavailable")).toBeVisible();
});
test("admin manages products and stock and reads reports", async ({ page }) => {
  await page.goto("/admin");
  await signIn(page, true);
  await expect(page.getByText("Sales overview")).toBeVisible();
  await page.getByLabel("Top products").fill("10");
  await page.getByText("Run report").click();
  await page.getByRole("button", { name: "Products", exact: true }).click();
  await page.getByRole("button", { name: "Add product" }).click();
  await page.getByLabel("Product name").fill("Test speaker");
  await page.getByLabel("SKU").fill("TEST-SPEAKER");
  await page.getByLabel("Price (₹)").fill("125.50");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Add product" })
    .click();
  const row = page.locator(".data-row").filter({ hasText: "TEST-SPEAKER" });
  await expect(row).toContainText("0 in stock");
  const id = (await row.innerText()).match(/#(\d+)/)![1];
  await row.getByText("Restock").click();
  await page.getByLabel("Units to add").fill("9");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Restock" })
    .click();
  await expect(row).toContainText("9 in stock");
  await row.getByText("Edit").click();
  await page.getByLabel("Product name").fill("Updated speaker");
  await page.getByText("Save changes").click();
  await expect(row).toContainText("Updated speaker");
  await page.getByText("Inventory", { exact: true }).click();
  await page.getByLabel("Product ID", { exact: true }).fill(id);
  await page.getByText("Look up").click();
  await expect(page.locator(".data-row")).toHaveCount(1);
  await expect(page.locator(".data-row")).toContainText("9 units");
  await page.getByRole("button", { name: "Products", exact: true }).click();
  await page.getByLabel("Archive Updated speaker").click();
  await page
    .getByRole("button", { name: "Archive product", exact: true })
    .click();
  await expect(page.getByText("Product archived.")).toBeVisible();
  await expect(row).toHaveCount(0);
});
test("mobile navigation and stock conflict keep the bag intact", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  expect(await page.evaluate(() => document.body.scrollWidth)).toBe(390);
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("navigation").getByText("Cameras").click();
  await expect(page).toHaveURL(/search=camera/);
  await page.getByRole("heading", { name: "Focus X1 Camera" }).click();
  await expect(page).toHaveURL(/\/products\/\d+$/);
  const id = Number(page.url().split("/").at(-1));
  await page.getByText("Add to bag").click();
  await page.getByText("Sign in to checkout").click();
  await signIn(page);
  await expect(page.getByText("Place order")).toBeEnabled();
  const headers = {
    Origin: process.env.STORE_ORIGIN!,
    "X-CSRF-Protection": "1",
  };
  const login = await request.post("/api/auth/login", {
    headers,
    data: {
      email: process.env.ADMIN_EMAIL,
      password: process.env.ADMIN_PASSWORD,
    },
  });
  const token = (await login.json()).access_token;
  const auth = { ...headers, Authorization: "Bearer " + token };
  const me = await request.get("/api/auth/me", { headers: auth });
  const order = await request.post("/api/orders/" + (await me.json()).id, {
    headers: auth,
    data: { items: [{ product_id: id, quantity: 12 }] },
  });
  expect(order.status()).toBe(201);
  await page.getByText("Place order").click();
  await expect(page.locator("main").getByRole("alert")).toContainText(/stock/i);
  await page.getByText("Refresh bag").click();
  await expect(page.getByText("Only 0 available")).toBeVisible();
  await expect(page.getByText("Place order")).toBeDisabled();
  await page.getByLabel("Remove Focus X1 Camera").click();
  await expect(page.getByText("Your bag is empty")).toBeVisible();
});
test("the proxy rejects forged origins, missing CSRF headers and other upstream paths", async ({
  request,
}) => {
  for (const headers of [
    { Origin: "https://invalid.example", "X-CSRF-Protection": "1" },
    { Origin: process.env.STORE_ORIGIN!, "X-CSRF-Protection": "" },
  ]) {
    expect((await request.post("/api/auth/logout", { headers })).status()).toBe(
      403,
    );
  }
  expect((await request.get("/api/openapi.json")).status()).toBe(404);
});
test("one rejected access token triggers one refresh and one retry", async ({
  page,
}) => {
  await page.goto("/account");
  await signIn(page);
  await expect(page.getByRole("heading", { name: "Profile" })).toBeVisible();
  let attempts = 0,
    rotations = 0;
  page.on("request", (req) => {
    if (new URL(req.url()).pathname === "/api/auth/refresh") rotations++;
  });
  await page.route("**/api/orders?*", async (route) => {
    attempts++;
    if (attempts === 1) {
      await route.continue({
        headers: {
          ...route.request().headers(),
          authorization: "Bearer invalid",
        },
      });
    } else await route.continue();
  });
  await page.getByRole("main").getByText("My orders").click();
  await expect(page.getByText("No orders yet")).toBeVisible();
  expect(attempts).toBe(2);
  expect(rotations).toBe(1);
});

test("a lost checkout response does not cause a second purchase", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Add Air Mini Earbuds to bag" })
    .click();
  await page.getByLabel("Shopping bag, 1 item").click();
  await page.getByText("Sign in to checkout").click();
  await signIn(page);
  let attempts = 0;
  await page.route("**/api/orders/*", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    attempts++;
    const response = await route.fetch();
    expect(response.status()).toBe(201);
    await route.abort("failed");
  });
  await page.getByText("Place order").click();
  await page.getByText("Check my orders").click();
  await expect(page.locator(".order-row")).toHaveCount(1);
  expect(attempts).toBe(1);
});

test("history pages keep the purchase price after an admin reprices an item", async ({
  page,
  request,
}) => {
  const headers = {
    Origin: process.env.STORE_ORIGIN!,
    "X-CSRF-Protection": "1",
  };
  const login = await request.post("/api/auth/login", {
    headers,
    data: {
      email: process.env.ADMIN_EMAIL,
      password: process.env.ADMIN_PASSWORD,
    },
  });
  const auth = {
    ...headers,
    Authorization: "Bearer " + (await login.json()).access_token,
  };
  const create = await request.post("/api/products", {
    headers: auth,
    data: {
      sku: "HIST-" + randomUUID(),
      name: "Snapshot fixture",
      price: "19.25",
      description: null,
    },
  });
  expect(create.status()).toBe(201);
  const { id } = await create.json();
  expect(
    (
      await request.post("/api/inventory", {
        headers: auth,
        data: { product_id: id, available_quantity: 9 },
      })
    ).status(),
  ).toBe(201);
  const credentials = {
    email: randomUUID() + "@example.com",
    password: randomUUID(),
  };
  const account = await request.post("/api/auth/register", {
    headers,
    data: credentials,
  });
  const buyer = (await account.json()).id;
  const token = await request.post("/api/auth/login", {
    headers,
    data: credentials,
  });
  const customer = {
    ...headers,
    Authorization: "Bearer " + (await token.json()).access_token,
  };
  for (let i = 0; i < 9; i++) {
    const order = await request.post("/api/orders/" + buyer, {
      headers: customer,
      data: { items: [{ product_id: id, quantity: 1 }] },
    });
    expect(order.status()).toBe(201);
  }
  expect(
    (
      await request.patch("/api/products/" + id, {
        headers: auth,
        data: { price: "35.00" },
      })
    ).status(),
  ).toBe(200);
  await page.goto("/orders?product_id=" + id);
  await page.getByLabel("Email address").fill(credentials.email);
  await page.locator("input[name=password]").fill(credentials.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.locator(".order-row")).toHaveCount(8);
  await page.getByText("Older orders").click();
  await expect(page.locator(".order-row")).toHaveCount(1);
  await page.locator(".order-row").click();
  await expect(page.locator(".receipt .line")).toContainText("₹19.25");
  await expect(page.locator(".summary")).toContainText("₹19.25");
  expect(
    (await request.delete("/api/products/" + id, { headers: auth })).status(),
  ).toBe(200);
});

test("live Desk Lamp shows its image and storefront writes refresh the catalog cache", async ({
  page,
  request,
}) => {
  const headers = {
    Origin: process.env.STORE_ORIGIN!,
    "X-CSRF-Protection": "1",
  };
  const login = await request.post("/api/auth/login", {
    headers,
    data: {
      email: process.env.ADMIN_EMAIL,
      password: process.env.ADMIN_PASSWORD,
    },
  });
  expect(login.ok()).toBe(true);
  const authorization = "Bearer " + (await login.json()).access_token;
  const auth = { ...headers, Authorization: authorization };
  const created = await request.post("/api/products", {
    headers: auth,
    data: {
      sku: "LEGACY-LAMP",
      name: "Desk Lamp",
      price: "91.47",
      description: null,
    },
  });
  expect(created.status()).toBe(201);
  const { id } = await created.json();

  // A direct write bypasses the storefront cache invalidation.
  const home = await request.get("/");
  expect(await home.text()).toContain("₹91.47");
  const updatedOutsideStore = await request.patch(
    new URL("/products/" + id, process.env.API_ORIGIN).href,
    { headers: { Authorization: authorization }, data: { price: "93.27" } },
  );
  expect(updatedOutsideStore.ok()).toBe(true);
  expect(await (await request.get("/?sort=newest")).text()).toContain("₹91.47");

  // A storefront write invalidates the cached first page immediately.
  const updatedInStore = await request.patch("/api/products/" + id, {
    headers: auth,
    data: { price: "95.37" },
  });
  expect(updatedInStore.ok()).toBe(true);
  await page.goto("/");
  const lamp = page.getByRole("article").filter({ hasText: "Desk Lamp" });
  await expect(lamp).toContainText("₹95.37");
  const photo = lamp.locator('img[src="/images/desk-lamp.webp"]');
  await expect(photo).toBeVisible();
  await expect
    .poll(() => photo.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBeGreaterThan(0);

  expect(
    (await request.delete("/api/products/" + id, { headers: auth })).ok(),
  ).toBe(true);
});

test("running the starter import again preserves existing products and inventory", async ({
  request,
}) => {
  const before = await (await request.get("/api/products?limit=100")).json();
  const { stdout } = await promisify(execFile)(process.execPath, [
    "scripts/seed.mjs",
    "--storefront",
    process.env.STORE_ORIGIN!,
  ]);
  expect(stdout).toContain("0 added, 10 already present.");
  const after = await (await request.get("/api/products?limit=100")).json();
  expect(after).toEqual(before);
});
