"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Bell, FolderKanban, LayoutDashboard, ListTodo, Menu, Moon, Settings, Sparkles, Sun, Users } from "lucide-react";
import { api } from "@/lib/api";
import { applyTheme, useAuth } from "./providers";

const links = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/tasks", label: "Tasks", icon: ListTodo },
  { href: "/assistant", label: "Assistant", icon: Sparkles, hide: "client" },
  { href: "/team", label: "Team", icon: Users, admin: true },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const { user, ready } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState<{ unread: number; items: { id: string; title: string; body: string; read_at: string | null }[] }>({ unread: 0, items: [] });
  const [showNotes, setShowNotes] = useState(false);
  const [dark, setDark] = useState(false);
  useEffect(() => { setDark(document.documentElement.classList.contains("dark")); }, [user]);

  useEffect(() => {
    if (ready && !user) router.replace("/login");
  }, [ready, user, router]);

  useEffect(() => {
    if (!user) return;
    api<typeof notes>("/api/v1/notifications").then(setNotes).catch(() => undefined);
  }, [user, pathname]);

  if (!ready || !user) return <div className="content"><p className="muted">Loading…</p></div>;

  async function logout() {
    await api("/api/v1/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  async function toggleTheme() {
    const next = document.documentElement.classList.contains("dark") ? "light" : "dark";
    applyTheme(next);
    setDark(next === "dark");
    await api("/api/v1/settings", { method: "PATCH", body: JSON.stringify({ theme: next }) }).catch(() => undefined);
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand">
          <div className="mark">A</div>
          <div>
            <strong>All-In-One</strong>
            <small>{user.organisation_name || "Simone"}</small>
          </div>
        </div>
        <nav>
          {links.filter((link) => (link.admin ? user.role === "admin" : link.hide !== user.role)).map((link) => {
            const Icon = link.icon;
            const active = link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
            return (
              <Link key={link.href} href={link.href} className={`nav-link ${active ? "active" : ""}`} onClick={() => setOpen(false)}>
                <Icon size={18} /> {link.label}
              </Link>
            );
          })}
        </nav>
        <div className="sidebar-foot">
          <strong>{user.name}</strong>
          <div className="muted" style={{ color: "var(--sidebar-muted)", fontSize: 13 }}>{user.role}</div>
          <button className="nav-link" onClick={logout} style={{ width: "100%", background: "transparent", border: 0, textAlign: "left" }}>Sign out</button>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" aria-label="Open menu" onClick={() => setOpen((value) => !value)}><Menu size={20} /></button>
          <div style={{ marginLeft: "auto", display: "flex", gap: 4, position: "relative" }}>
            <button className="icon-btn" aria-label="Notifications" onClick={() => setShowNotes((value) => !value)}>
              <Bell size={18} />
              {notes.unread ? <span className="note-count">{notes.unread}</span> : null}
            </button>
            <button className="icon-btn" aria-label="Toggle colour theme" onClick={toggleTheme}>{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
            {showNotes ? (
              <div className="card menu-panel">
                <strong>Notifications</strong>
                <div className="list" style={{ marginTop: 10 }}>
                  {notes.items.length === 0 ? <p className="muted">Nothing waiting.</p> : notes.items.slice(0, 8).map((item) => (
                    <button key={item.id} className="icon-btn" style={{ textAlign: "left", width: "100%" }} onClick={async () => {
                      await api(`/api/v1/notifications/${item.id}/read`, { method: "POST" });
                      setNotes(await api("/api/v1/notifications"));
                    }}>
                      <div style={{ fontWeight: item.read_at ? 400 : 650 }}>{item.title}</div>
                      <div className="muted" style={{ fontSize: 13 }}>{item.body}</div>
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </header>
        <div className="content">{children}</div>
      </div>
    </div>
  );
}
