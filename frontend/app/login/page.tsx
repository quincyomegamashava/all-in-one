"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, api } from "@/lib/api";
import { Button, TextField, showField } from "@/components/ui";
import { useAuth } from "@/components/providers";

export default function LoginPage() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setFields({});
    try {
      await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      await refresh();
      router.replace("/");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        setFields(err.fields);
      } else setError("Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <form className="card" style={{ width: "min(420px, 100%)" }} onSubmit={submit}>
        <div className="mark" style={{ marginBottom: 12 }}>A</div>
        <h1 className="page-title">Sign in</h1>
        <p className="muted">All-In-One for Simone. Accounts are by invitation.</p>
        {error ? <p className="field-error" role="alert">{error}</p> : null}
        <TextField label="Email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} error={showField(fields, "email")} required />
        <TextField label="Password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} error={showField(fields, "password")} required />
        <Button variant="primary" type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</Button>
        <p className="muted" style={{ marginTop: 16, fontSize: 13 }}>Forgot the password? If email is not set up, reset it with the server command in the README.</p>
      </form>
    </main>
  );
}
