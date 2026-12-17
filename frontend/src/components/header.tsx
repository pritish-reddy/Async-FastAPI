"use client";
import { useEffect, useRef, useState } from "react";
import Form from "next/form";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronDown,
  Heart,
  Menu,
  Search,
  ShoppingBag,
  UserRound,
  X,
} from "lucide-react";
import { useBasket } from "@/features/store/basket";
import { useSession } from "@/features/auth/session";
import { categories, href } from "@/lib/store";

export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="Forma home">
      <svg
        width="32"
        height="32"
        viewBox="0 0 32 32"
        fill="currentColor"
        aria-hidden
      >
        <path d="M9 2h23l-4 7H5zM4 12h21l-4 7H0zM4 22h10l-5 8H0z" />
      </svg>
      Forma
    </Link>
  );
}
export function Header() {
  const { saved, bag, ready } = useBasket();
  const { user } = useSession();
  const count = Object.values(bag).reduce((a, b) => a + b, 0);
  const [open, setOpen] = useState("");
  const root = useRef<HTMLElement>(null);
  const pathname = usePathname();
  useEffect(() => {
    const click = (e: MouseEvent) => {
      if (root.current && !e.composedPath().includes(root.current)) setOpen("");
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen("");
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("click", click);
      document.removeEventListener("keydown", key);
    };
  }, []);
  function toggle(name: string) {
    setOpen(open === name ? "" : name);
  }
  return (
    <header
      className="wrap header"
      ref={root}
      onClick={(e) => {
        if ((e.target as Element).closest("a")) setOpen("");
      }}
    >
      <button
        disabled={!ready}
        className="icon mobile"
        aria-expanded={open === "menu"}
        aria-label="Menu"
        onClick={() => toggle("menu")}
      >
        {open === "menu" ? <X /> : <Menu />}
      </button>
      <Brand />
      <nav
        aria-label="Main navigation"
        className={open === "menu" ? "expanded" : ""}
      >
        <Link className={pathname === "/" ? "active" : ""} href="/">
          Shop
        </Link>
        <button
          className="categories"
          aria-expanded={open === "categories"}
          onClick={() => toggle("categories")}
        >
          Categories
          <ChevronDown size={15} />
        </button>
        <div
          className={open === "categories" ? "dropdown visible" : "dropdown"}
        >
          {categories.slice(1).map(([name, search]) => (
            <Link key={name} href={href({ search })}>
              {name}
            </Link>
          ))}
        </div>
        <Link href="/?sort=newest#products">New arrivals</Link>
        <Link
          href="/orders"
          className={pathname.startsWith("/orders") ? "active" : ""}
        >
          My orders
        </Link>
      </nav>
      <div className="tools">
        <button
          disabled={!ready}
          className="icon mobile"
          aria-label="Search"
          onClick={() => toggle("search")}
        >
          <Search />
        </button>
        <Form
          action="/#products"
          className={open === "search" ? "search expanded" : "search"}
          role="search"
          onSubmit={() => setOpen("")}
        >
          <button aria-label="Submit search">
            <Search size={19} />
          </button>
          <input
            type="search"
            aria-label="Search products"
            placeholder="Search products..."
            name="search"
            maxLength={200}
          />
        </Form>
        <Link href="/saved" className="icon" aria-label="Saved items">
          <Heart />
          {saved.length > 0 && <i />}
        </Link>
        <Link href="/account" className="icon" aria-label="Account">
          {user ? (
            <span className="avatar">{user.email.charAt(0).toUpperCase()}</span>
          ) : (
            <UserRound />
          )}
        </Link>
        <Link
          href="/bag"
          className="icon"
          aria-label={
            "Shopping bag, " + count + (count === 1 ? " item" : " items")
          }
        >
          <ShoppingBag />
          <span className="count">{count}</span>
        </Link>
      </div>
    </header>
  );
}
