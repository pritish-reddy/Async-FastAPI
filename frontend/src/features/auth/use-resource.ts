"use client";
import { useEffect, useState } from "react";
import { useSession } from "./session";
import { message } from "@/lib/store";
export function useResource<T>(path: string) {
  const { api } = useSession();
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{
    path: string;
    revision: number;
    data?: T;
    error?: string;
  }>();
  useEffect(() => {
    let active = true;
    api<T>(path)
      .then((data) => {
        if (active) setResult({ path, revision, data });
      })
      .catch((e) => {
        if (active) setResult({ path, revision, error: message(e) });
      });
    return () => {
      active = false;
    };
  }, [api, path, revision]);
  return {
    ...(result?.path === path && result.revision === revision ? result : {}),
    reload: () => setRevision((n) => n + 1),
  };
}
