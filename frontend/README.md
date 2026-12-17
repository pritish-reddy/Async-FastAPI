# Forma

A Next.js, React and TypeScript storefront for the [FastAPI e-commerce backend](../README.md). Customers can browse the catalog, save items, build a bag and place orders. Administrators can edit products, add stock and review sales.

![Forma shop with a featured product, category shortcuts and a catalog grid](docs/storefront.webp)

[Mobile preview](docs/mobile.webp) · [Local demo](#local-demo) · [Connect an existing API](#connect-an-existing-api) · [Browser tests](#browser-tests) · [Deployment](#deployment)

## Local demo

Use Linux or WSL, Node.js 22.13 or newer, npm, uv, Python 3.15 and local PostgreSQL server tools with `pg_config`, `initdb`, `pg_ctl` and `pg_trgm`. Run as a regular user. The demo needs no running database, Docker, Redis or cloud credentials.

From the repository root, run the following commands.

```bash
cd frontend
npm ci
npm run demo
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). The [launcher](scripts/local_stack.py) creates a temporary PostgreSQL cluster with a private Unix socket, runs the existing migrations, starts FastAPI on a free local port, adds ten sample products and starts Next.js. Stop it with Ctrl+C. The database and its accounts disappear on shutdown. The bag and saved IDs remain in that browser. A private window keeps the demo separate from other local sessions.

If port 3000 is occupied, run `PORT=3100 npm run demo` and open [http://127.0.0.1:3100](http://127.0.0.1:3100).

1. Open **Account**, choose **Create account** and enter a valid email and a 15–128 character test password.
2. Add two products, change a quantity, then choose **Place order**. FastAPI checks stock and prices in the order transaction. No payment is taken.
3. Open **View order**, reload the page to exercise session recovery, then select **Orders with this item** to filter history.
4. Sign out before switching accounts. A customer opening **Store admin** should see an access error.

To try admin tools, start the demo with a temporary password of 15–128 characters. Bash can read it without putting the value in your command history.

```bash
read -rsp 'Demo admin password: ' demo_password
DEMO_ADMIN_PASSWORD="$demo_password" npm run demo
unset demo_password
```

Sign in as `admin@example.com` at [Store admin](http://127.0.0.1:3000/admin). Without this variable the launcher generates a random password for setup. Products start at zero stock. Use **Restock** to add units. Archiving reserves the SKU and removes the item from the public catalog. The UTC sales report excludes pending orders, so an empty report after a demo checkout is expected.

## Connect an existing API

Start the [backend](../README.md#run-locally). For local HTTP, use `AUTH_COOKIE_SECURE=false` in FastAPI. In `frontend/`, run `npm ci` once, then `npm run dev`. The server defaults to `http://127.0.0.1:8000`. Override it in the ignored `frontend/.env.local` if needed.

| Server setting | Purpose |
| --- | --- |
| `API_ORIGIN` | FastAPI origin reachable from the Next.js server, without an API path. |
| `STORE_ORIGIN` | Exact origin in the browser, including scheme and any port. Set it explicitly behind a proxy. |

Use a single hostname consistently. `localhost` and `127.0.0.1` are different origins. In development only, an unreachable default API shows a local read-only sample catalog. Preview products cannot be ordered. An empty live catalog stays empty.

To populate a **local development database**, [create a local administrator](../README.md#set-up-a-local-administrator) first. The following optional command adds missing sample SKUs and 12 units per new product. It only accepts a loopback API address. Verify that your local API points at a development database before seeding. The script reads shell variables directly.

```bash
read -rsp 'Local admin password: ' admin_password
ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD="$admin_password" npm run seed
unset admin_password
```

## Add the starter catalog to a deployed storefront

Run this once from `frontend/`. Replace the URL with the public **Next.js** domain. Use your existing store admin email and password.

```bash
(
  read -rp 'Admin email: ' ADMIN_EMAIL
  read -rsp 'Admin password: ' ADMIN_PASSWORD
  printf '\n'
  export ADMIN_EMAIL ADMIN_PASSWORD
  npm run seed -- --storefront https://your-storefront.up.railway.app
)
```

The command uses the deployed storefront's admin API. It adds the ten pictured products with 12 units each and skips existing SKUs without changing their stock. If the import reports that a product was created but its stock could not be confirmed, check its quantity in Store admin before restocking it.

## How a request works

- [Home](src/app/page.tsx) and [product detail](src/app/products/%5Bid%5D/page.tsx) fetch public products on the server. Search, filters, sort and page live in the URL. Category shortcuts use the API’s name search. The API has no category field.
- [Header](src/components/header.tsx), [bag](src/features/store/basket.tsx) and [checkout](src/features/store/selection.tsx) are interactive React components. Local storage holds product IDs and quantities for this browser. The bag and up to 100 saved IDs are shared by accounts on this device. Price and availability are fetched again when the bag opens. Only IDs and quantities go to checkout. The storefront interprets prices as INR.
- [Artwork](src/lib/images.json) maps SKUs to WebP filenames in [public/images](public/images). Add a local image and a matching mapping without the extension, then rebuild. Unknown SKUs show a neutral product icon. The sample products and generated images are illustrative.
- [Session management](src/features/auth/session.tsx) keeps the access JWT in memory. The [API route](src/app/api/%5B...path%5D/route.ts) accepts specific methods and paths and requires the storefront origin and CSRF header for writes. It translates the verified origin for FastAPI and scopes the HttpOnly refresh cookie to `/api/auth`. The client restores the session on reload and refreshes once after a protected request returns 401. Web Locks coordinate rotation across supported tabs.
- [Order history](src/features/orders/orders.tsx) uses FastAPI cursors and purchase-time prices. If checkout loses its confirmation, check **My orders** before retrying. The backend lacks an idempotency key.
- [Admin](src/features/admin/dashboard.tsx) opens with an authorized sales report because the public profile omits the admin flag. FastAPI verifies permissions on every protected operation.

## Browser tests

With the demo prerequisites installed, run these commands from `frontend/`.

```bash
npx playwright install --with-deps --only-shell chromium
npm run lint
npm run typecheck
npm run build
npm test
```

The [Playwright suite](tests/store.spec.ts) runs the built application against real FastAPI and a new disposable PostgreSQL cluster. It covers browsing, checkout, customer isolation, cookie rotation, lost confirmations, a competing stock purchase, product administration and historical pricing. The [CI workflow](../.github/workflows/ci.yml) runs the storefront checks in a separate job.

## Deployment

Deploy `frontend/` as a separate Node.js service. Install with `npm ci`, build with `npm run build` and run `npm start`. The server reads `PORT`. The root Dockerfile continues to build FastAPI. Keep database credentials, the signing key and the password pepper in FastAPI only.

Set `STORE_ORIGIN` to the public HTTPS storefront origin and `API_ORIGIN` to the backend origin. Enable `AUTH_COOKIE_SECURE=true` on FastAPI. Confirm the backend sees the correct scheme and host for its origin check. Verify sign-in, refresh after reload, sign-out and cookie deletion on the deployed host. Use a controlled staging account and inventory for checkout checks.

Before taking real orders, review the [backend limits](../README.md#current-limits), including pending-only checkout, restock overflow and missing login throttling. The browser suite exercises local Chromium. It does not validate hosted TLS, proxy settings or other browser engines.
