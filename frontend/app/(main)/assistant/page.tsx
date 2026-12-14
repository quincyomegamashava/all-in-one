"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, api, streamMessage } from "@/lib/api";
import { Banner, Button } from "@/components/ui";
import { useAuth } from "@/components/providers";

type Conversation = { id: string; title: string };
type Message = { id?: string; role: string; content: string; context_refs?: { type: string; id: string; label: string }[] };

export default function AssistantPage() {
  const { user } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [current, setCurrent] = useState<string>("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState<{ configured: boolean; provider: string; model: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);

  async function refreshList() {
    const data = await api<{ items: Conversation[] }>("/api/v1/ai/conversations");
    setConversations(data.items);
    return data.items;
  }
  useEffect(() => {
    if (!user || user.role === "client") return;
    api<{ configured: boolean; provider: string; model: string }>("/api/v1/ai/providers/status").then(setStatus).catch((err) => setError(err.message));
    refreshList().then((items) => { if (items[0]) open(items[0].id); }).catch((err) => setError(err.message));
  }, [user]);

  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages, busy]);

  async function open(id: string) {
    setCurrent(id);
    const data = await api<{ messages: Message[] }>(`/api/v1/ai/conversations/${id}`);
    setMessages(data.messages);
  }

  async function send(event: React.FormEvent) {
    event.preventDefault();
    if (!draft.trim()) return;
    setError("");
    setBusy(true);
    let id = current;
    try {
      if (!id) {
        const created = await api<Conversation>("/api/v1/ai/conversations", { method: "POST", body: JSON.stringify({ title: "New conversation" }) });
        id = created.id;
        setCurrent(id);
      }
      const content = draft.trim();
      setDraft("");
      setMessages((items) => [...items, { role: "user", content }, { role: "assistant", content: "" }]);
      const result = await streamMessage(id, content, (delta) => {
        setMessages((items) => {
          const copy = [...items];
          const last = copy[copy.length - 1];
          if (last?.role === "assistant") copy[copy.length - 1] = { ...last, content: last.content + delta };
          return copy;
        });
      });
      setMessages((items) => {
        const copy = [...items];
        const last = copy[copy.length - 1];
        if (last?.role === "assistant") copy[copy.length - 1] = { ...last, context_refs: result.context_refs };
        return copy;
      });
      await refreshList();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The assistant is unavailable. Projects and tasks still work.");
    } finally {
      setBusy(false);
    }
  }

  if (user?.role === "client") return <Banner>The assistant is for the studio team.</Banner>;

  return (
    <div>
      <h1 className="page-title">Assistant</h1>
      <p className="muted">Answers use the projects and tasks you can see, and each one lists its sources. The provider key stays on the server.</p>
      {status && !status.configured ? <Banner tone="error">AI is not configured. Add the provider key in the server environment. The rest of All-In-One keeps working.</Banner> : null}
      {status?.configured ? <p className="muted">Provider {status.provider} · model {status.model}</p> : null}
      {error ? <Banner tone="error">{error}</Banner> : null}
      <div className="chat" style={{ marginTop: 14 }}>
        <aside className="card">
          <Button variant="primary" onClick={async () => { const created = await api<Conversation>("/api/v1/ai/conversations", { method: "POST", body: JSON.stringify({}) }); await refreshList(); open(created.id); }}>New chat</Button>
          <div className="list" style={{ marginTop: 10 }}>
            {conversations.map((item) => (
              <button key={item.id} className={`nav-link ${item.id === current ? "active" : ""}`} style={{ color: "inherit", background: item.id === current ? "var(--line)" : "transparent" }} onClick={() => open(item.id)}>{item.title}</button>
            ))}
          </div>
        </aside>
        <section className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div ref={scroller} style={{ display: "flex", flexDirection: "column", gap: 10, height: 420, overflow: "auto" }}>
            {messages.length === 0 ? <p className="muted">Ask what is overdue, or what is due this week.</p> : null}
            {messages.map((message, index) => (
              <div key={index} className={`bubble ${message.role}`}>
                {message.content || (busy && index === messages.length - 1 ? "…" : "")}
                {message.context_refs?.length ? (
                  <div className="chips" style={{ marginTop: 8 }}>
                    {message.context_refs.map((ref) => <span key={`${ref.type}-${ref.id}`} className="chip">{ref.type}: {ref.label}</span>)}
                  </div>
                ) : null}
              </div>
            ))}
          </div>
          <form onSubmit={send} style={{ display: "flex", gap: 8 }}>
            <input aria-label="Message" value={draft} onChange={(event) => setDraft(event.target.value)} style={{ flex: 1, border: "1px solid var(--line)", borderRadius: 12, padding: 10, background: "var(--bg)" }} />
            <Button variant="primary" type="submit" disabled={busy}>{busy ? "Sending…" : "Send"}</Button>
          </form>
        </section>
      </div>
    </div>
  );
}
