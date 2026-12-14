"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { Button, TextField } from "@/components/ui";

function ResetForm() {
  const params = useSearchParams();
  const [token, setToken] = useState(params.get("token") || "");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api("/api/v1/auth/password-reset/confirm", { method: "POST", body: JSON.stringify({ token, password }) });
      setMessage("Password updated. You can sign in.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The reset did not work.");
    }
  }

  return (
    <form className="card" style={{ width: "min(440px, 100%)" }} onSubmit={submit}>
      <h1 className="page-title">Reset password</h1>
      <p className="muted">If you were sent a link, the token is filled in. Without email configured, an admin resets the password on the server.</p>
      {error ? <p className="field-error" role="alert">{error}</p> : null}
      {message ? <p role="status">{message}</p> : null}
      <TextField label="Reset token" value={token} onChange={(event) => setToken(event.target.value)} required />
      <TextField label="New password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={10} required />
      <Button variant="primary" type="submit">Update password</Button>
    </form>
  );
}

export default function ResetPage() {
  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <Suspense fallback={<p>Loading…</p>}>
        <ResetForm />
      </Suspense>
    </main>
  );
}
