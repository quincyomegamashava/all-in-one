export class ApiError extends Error {
  status: number;
  code: string;
  fields: Record<string, string>;

  constructor(status: number, code: string, message: string, fields: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

function csrfToken(): string {
  const match = document.cookie.match(/(?:^|; )aio_csrf=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : "";
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  const method = (init.method || "GET").toUpperCase();
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (method !== "GET" && method !== "HEAD") headers.set("X-CSRF-Token", csrfToken());
  const response = await fetch(path, { ...init, headers, credentials: "include" });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = data.error || {};
    if (
      response.status === 401 &&
      typeof window !== "undefined" &&
      !["/login", "/invite", "/reset-password"].some((prefix) => window.location.pathname.startsWith(prefix))
    ) {
      window.location.href = "/login";
    }
    throw new ApiError(response.status, error.code || "error", error.message || "Request failed", error.fields || {});
  }
  return data as T;
}

export async function streamMessage(conversationId: string, content: string, onDelta: (text: string) => void): Promise<{ context_refs: { type: string; id: string; label: string }[] }> {
  const response = await fetch(`/api/v1/ai/conversations/${conversationId}/messages`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      "X-CSRF-Token": csrfToken(),
    },
    body: JSON.stringify({ content }),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const error = data.error || {};
    throw new ApiError(response.status, error.code || "ai_unavailable", error.message || "The assistant is unavailable.", error.fields || {});
  }
  const reader = response.body?.getReader();
  if (!reader) throw new ApiError(500, "ai_unavailable", "The assistant did not return a stream.");
  const decoder = new TextDecoder();
  let buffer = "";
  let refs: { type: string; id: string; label: string }[] = [];
  let streamError = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";
    for (const block of blocks) {
      let event = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        if (line.startsWith("data:")) data = line.slice(5).trim();
      }
      if (!data) continue;
      const payload = JSON.parse(data);
      if (event === "delta") onDelta(payload.content || "");
      if (event === "done") refs = payload.context_refs || [];
      if (event === "error") streamError = payload.message || "The assistant failed.";
    }
  }
  if (streamError) throw new ApiError(503, "ai_unavailable", streamError);
  return { context_refs: refs };
}
