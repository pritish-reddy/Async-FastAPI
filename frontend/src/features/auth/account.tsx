"use client";
import { useState, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Eye,
  EyeOff,
  LogOut,
  Package,
  Settings,
  Heart,
} from "lucide-react";
import { useSession } from "./session";
import { request } from "@/lib/client";
import { date, message } from "@/lib/store";

export function SignIn({ hint }: { hint?: string }) {
  const { login } = useSession();
  const [create, setCreate] = useState(false);
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = new FormData(e.currentTarget);
    const credentials = {
      email: String(form.get("email")).trim(),
      password: String(form.get("password")),
    };
    setBusy(true);
    setError("");
    let registered = false;
    try {
      if (create) {
        await request("/auth/register", "POST", credentials);
        registered = true;
      }
      await login(credentials);
    } catch (e) {
      if (registered) setCreate(false);
      setError(
        (registered ? "Account created. Please sign in. " : "") + message(e),
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="sheet account">
      <p className="eyebrow">Forma account</p>
      <h1>{create ? "Create account" : "Sign in"}</h1>
      {hint && <p>{hint}</p>}
      <form method="post" className="stack" onSubmit={submit}>
        <label>
          Email address
          <input
            required
            name="email"
            type="email"
            maxLength={255}
            autoComplete="email"
          />
        </label>
        <label>
          Password
          <span className="password">
            <input
              type={visible ? "text" : "password"}
              required
              name="password"
              minLength={create ? 15 : 1}
              maxLength={128}
              autoComplete={create ? "new-password" : "current-password"}
            />
            <button
              type="button"
              className="icon"
              onClick={() => setVisible(!visible)}
              aria-label={visible ? "Hide password" : "Show password"}
            >
              {visible ? <EyeOff /> : <Eye />}
            </button>
          </span>
        </label>
        {create && <small>Use 15 to 128 characters.</small>}
        {error && <p role="alert">{error}</p>}
        <button disabled={busy} className="primary">
          {busy ? "Please wait…" : create ? "Create account" : "Sign in"}
          <ArrowRight />
        </button>
        <button
          type="button"
          disabled={busy}
          className="text-button"
          onClick={() => {
            setCreate(!create);
            setError("");
          }}
        >
          {create
            ? "Already registered? Sign in"
            : "New to Forma? Create account"}
        </button>
      </form>
    </section>
  );
}

export function Protected({
  children,
  hint,
}: {
  children: ReactNode;
  hint: string;
}) {
  const { loading, user } = useSession();
  if (loading)
    return (
      <p className="notice" role="status">
        Checking your session…
      </p>
    );
  return user ? <div key={user.id}>{children}</div> : <SignIn hint={hint} />;
}

export function Profile() {
  const { user, logout } = useSession();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  return (
    <section className="sheet account">
      <p className="eyebrow">My account</p>
      <h1>Profile</h1>
      <b>{user.email}</b>
      <p>Member since {date(user.created_at)}</p>
      <div className="stack">
        <Link href="/orders" className="secondary">
          <Package />
          My orders
        </Link>
        <Link href="/saved" className="secondary">
          <Heart />
          Saved items
        </Link>
        <Link href="/admin" className="secondary">
          <Settings />
          Store admin
        </Link>
        <button
          className="primary"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            try {
              await logout();
            } catch (e) {
              setError(message(e));
              setBusy(false);
            }
          }}
        >
          <LogOut />
          Sign out
        </button>
        {error && <p role="alert">{error}</p>}
      </div>
    </section>
  );
}
