"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Banner, Button, SelectField, TextField, messageOf } from "@/components/ui";
import { useAuth, useToast } from "@/components/providers";

type Person = { id: string; name: string; email: string; role: string; is_owner: boolean };
type Invite = { id: string; email: string; role: string; invite_url?: string; email_status?: string };

export default function TeamPage() {
  const { user } = useAuth();
  const toast = useToast();
  const [people, setPeople] = useState<Person[]>([]);
  const [link, setLink] = useState("");
  const [error, setError] = useState("");

  function load() { api<{ items: Person[] }>("/api/v1/users").then((data) => setPeople(data.items)).catch((err) => setError(messageOf(err))); }
  useEffect(() => { if (user?.role === "admin") load(); }, [user]);
  if (user && user.role !== "admin") return <Banner>Only an admin can invite people.</Banner>;

  return (
    <div>
      <h1 className="page-title">Team</h1>
      <p className="muted">Public registration is off. Invite staff or a client, then share the link. Email sends only when SMTP is configured.</p>
      {error ? <Banner tone="error">{error}</Banner> : null}
      <form className="card" onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const created = await api<Invite>("/api/v1/users/invitations", { method: "POST", body: JSON.stringify({ email: data.get("email"), name: data.get("name") || "", role: data.get("role") }) });
        setLink(created.invite_url || "");
        toast(created.email_status === "sent" ? "Invitation emailed" : "Invitation created. Copy the link.");
        load();
      }}>
        <div className="form-grid">
          <TextField label="Name" name="name" />
          <TextField label="Email" name="email" type="email" required />
          <SelectField label="Role" name="role" defaultValue="staff">
            <option value="admin">Admin</option>
            <option value="staff">Staff</option>
            <option value="client">Client</option>
          </SelectField>
        </div>
        <Button variant="primary" type="submit">Create invitation</Button>
        {link ? <p>Invite link: <a href={link}>{link}</a></p> : null}
      </form>
      <section className="card" style={{ marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>People</h2>
        {people.map((person) => <div key={person.id} style={{ marginBottom: 8 }}>{person.name} · {person.email} · {person.role}{person.is_owner ? " · owner" : ""}</div>)}
      </section>
    </div>
  );
}
