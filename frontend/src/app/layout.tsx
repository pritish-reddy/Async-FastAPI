import type { Metadata } from "next";
import Link from "next/link";
import "@fontsource-variable/dm-sans/index.css";
import "./globals.css";
import { Session } from "@/features/auth/session";
import { BasketProvider } from "@/features/store/basket";
import { Header, Brand } from "@/components/header";
export const metadata: Metadata = {
  title: { default: "Forma — Everyday tech", template: "%s · Forma" },
  description:
    "Discover thoughtfully designed headphones, cameras, speakers and everyday tech at Forma.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <Session>
          <BasketProvider>
            <Header />
            <main id="main" className="wrap">
              {children}
            </main>
            <footer className="wrap">
              <Brand />
              <Link href="/">Shop</Link>
              <Link href="/account">Account</Link>
              <Link href="/orders">My orders</Link>
              <Link href="/admin">Store admin</Link>
            </footer>
          </BasketProvider>
        </Session>
      </body>
    </html>
  );
}
