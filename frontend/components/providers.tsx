"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";

export type SessionUser = {
  id: string;
  email: string;
  name: string;
  role: "admin" | "staff" | "client";
  is_owner: boolean;
  timezone: string;
  organisation_id: string;
  organisation_name: string;
  settings: { theme: string; exclude_notes_from_ai: boolean; notification_email: boolean };
};

const AuthContext = createContext<{ user: SessionUser | null; ready: boolean; refresh: () => Promise<void> }>({
  user: null,
  ready: false,
  refresh: async () => undefined,
});
const ToastContext = createContext<(message: string) => void>(() => undefined);

export function useAuth() {
  return useContext(AuthContext);
}
export function useToast() {
  return useContext(ToastContext);
}

export function applyTheme(theme: string) {
  const dark = theme === "dark" || (theme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  localStorage.setItem("aio-theme", dark ? "dark" : "light");
}

export function Providers({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [ready, setReady] = useState(false);
  const [toast, setToast] = useState("");

  async function refresh() {
    try {
      const me = await api<SessionUser>("/api/v1/auth/me");
      setUser(me);
      if (me.settings?.theme && me.settings.theme !== "system") applyTheme(me.settings.theme);
    } catch {
      setUser(null);
    } finally {
      setReady(true);
    }
  }

  useEffect(() => {
    refresh();
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }, []);

  return (
    <AuthContext.Provider value={{ user, ready, refresh }}>
      <ToastContext.Provider value={(message) => { setToast(message); window.setTimeout(() => setToast(""), 3200); }}>
        {children}
        {toast ? <div className="toast" role="status">{toast}</div> : null}
      </ToastContext.Provider>
    </AuthContext.Provider>
  );
}
