"use client";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import type { User, Token } from "@/lib/types";
import { ApiError, request } from "@/lib/client";

type Credentials = { email: string; password: string };
type Grant = { token: string; user: User };
type Auth = {
  user: User | null;
  loading: boolean;
  login: (credentials: Credentials) => Promise<void>;
  logout: () => Promise<void>;
  api: <T>(path: string, method?: string, body?: unknown) => Promise<T>;
};
const Context = createContext<Auth | null>(null);
export function useSession() {
  return useContext(Context)!;
}

// A refresh token is single-use. Serialize session changes across tabs as well.
function exclusive<T>(work: () => Promise<T>) {
  return navigator.locks
    ? navigator.locks.request("forma-session", work)
    : work();
}
export function Session({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const grant = useRef<Grant | null>(null);
  const pending = useRef<Promise<Grant> | null>(null);
  const channel = useRef<BroadcastChannel | null>(null);
  const apply = useCallback(async (token?: string) => {
    const next = token
      ? {
          token,
          user: await request<User>("/auth/me", "GET", undefined, token),
        }
      : null;
    grant.current = next;
    setUser(next?.user ?? null);
    return next;
  }, []);
  const refresh = useCallback(() => {
    if (!pending.current) {
      pending.current = exclusive(async () => {
        try {
          const { access_token } = await request<Token>(
            "/auth/refresh",
            "POST",
          );
          return (await apply(access_token))!;
        } catch (e) {
          if (e instanceof ApiError && e.status === 401) await apply();
          throw e;
        }
      }).finally(() => {
        pending.current = null;
      });
    }
    return pending.current;
  }, [apply]);

  useEffect(() => {
    let active = true;
    const sync = async () => {
      try {
        const { present } = await request<{ present: boolean }>(
          "/auth/session",
        );
        if (!active) return;
        if (present) await refresh();
        else await apply();
      } catch {
        if (active) await apply();
      } finally {
        if (active) setLoading(false);
      }
    };
    void sync();
    if ("BroadcastChannel" in window) {
      channel.current = new BroadcastChannel("forma-accounts");
      channel.current.onmessage = () => window.location.reload();
    }
    return () => {
      active = false;
      channel.current?.close();
    };
  }, [apply, refresh]);

  async function login(credentials: Credentials) {
    await exclusive(async () => {
      const { access_token } = await request<Token>(
        "/auth/login",
        "POST",
        credentials,
      );
      await apply(access_token);
      channel.current?.postMessage("changed");
    });
  }
  async function logout() {
    await exclusive(async () => {
      await request("/auth/logout", "POST");
      await apply();
      channel.current?.postMessage("changed");
    });
  }
  const api = useCallback(
    async <T,>(path: string, method = "GET", body?: unknown): Promise<T> => {
      const current = grant.current;
      if (!current) throw new ApiError("Sign in to continue.", 401);
      try {
        return await request<T>(path, method, body, current.token);
      } catch (e) {
        // Only an explicit authentication rejection is safe to retry for writes.
        if (!(e instanceof ApiError) || e.status !== 401) throw e;
        const renewed =
          grant.current === current ? await refresh() : grant.current;
        if (renewed?.user.id !== current.user.id)
          throw new ApiError("Your account changed. Reload the page.", 401);
        return request<T>(path, method, body, renewed.token);
      }
    },
    [refresh],
  );
  return (
    <Context.Provider value={{ user, loading, login, logout, api }}>
      {children}
    </Context.Provider>
  );
}
