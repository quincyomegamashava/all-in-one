"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ApiError, api } from "@/lib/api";
import { Button, TextField } from "@/components/ui";
import { useAuth } from "@/components/providers";

export default function InvitePage() {
  const params = useParams<{ token: string }>();
  const router = useRouter();
  const { refresh } = useAuth();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api("/api/v1/auth/accept-invite", { method: "POST", body: JSON.stringify({ token: params.token, name, password }) });
      await refresh();
      router.replace("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "This invitation could not be accepted.");
    }
  }

  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <form className="card" style={{ width: "min(440px, 100%)" }} onSubmit={submit}>
        <h1 className="page-title">Accept invitation</h1>
        <p className="muted">Choose the name and password you will use to sign in.</p>
        {error ? <p className="field-error" role="alert">{error}</p> : null}
        <TextField label="Your name" value={name} onChange={(event) => setName(event.target.value)} required />
        <TextField label="Password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={10} required />
        <Button variant="primary" type="submit">Create account</Button>
      </form>
    </main>
  );
}
