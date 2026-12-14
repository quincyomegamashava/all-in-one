"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { Banner, Button, SelectField, TextField, messageOf } from "@/components/ui";
import { applyTheme, useAuth, useToast } from "@/components/providers";

type Settings = {
  name: string; email: string; timezone: string; theme: string; exclude_notes_from_ai: boolean; notification_email: boolean; smtp_configured: boolean;
  ai?: { provider: string; configured: boolean; model: string; monthly_budget_usd: number; month_cost_usd: number; daily_request_limit: number; daily_requests: number; data_sent: string };
};

export default function SettingsPage() {
  const { refresh } = useAuth();
  const toast = useToast();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState("");
  const [passwordError, setPasswordError] = useState("");

  function load() { api<Settings>("/api/v1/settings").then(setSettings).catch((err) => setError(messageOf(err))); }
  useEffect(() => { load(); }, []);

  if (error) return <Banner tone="error">{error}</Banner>;
  if (!settings) return <p className="muted">Loading settings…</p>;

  return (
    <div>
      <h1 className="page-title">Settings</h1>
      <form className="card" onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const theme = String(data.get("theme"));
        await api("/api/v1/settings", { method: "PATCH", body: JSON.stringify({
          name: data.get("name"),
          timezone: data.get("timezone"),
          theme,
          exclude_notes_from_ai: data.get("exclude_notes_from_ai") === "on",
          notification_email: data.get("notification_email") === "on",
        }) });
        applyTheme(theme);
        await refresh();
        toast("Settings saved");
        load();
      }}>
        <TextField label="Name" name="name" defaultValue={settings.name} />
        <TextField label="Email" value={settings.email} disabled />
        <TextField label="Timezone" name="timezone" defaultValue={settings.timezone} />
        <SelectField label="Theme" name="theme" defaultValue={settings.theme}>
          <option value="system">Match this device</option>
          <option value="light">Light</option>
          <option value="dark">Dark</option>
        </SelectField>
        <label className="field"><span><input type="checkbox" name="exclude_notes_from_ai" defaultChecked={settings.exclude_notes_from_ai} /> Exclude notes from AI context</span></label>
        <label className="field"><span><input type="checkbox" name="notification_email" defaultChecked={settings.notification_email} /> Email me when notifications are created</span></label>
        <p className="muted">{settings.smtp_configured ? "Email delivery is configured, so the preference above will send mail." : "That preference is saved, but email stays off until SMTP_HOST is set on the server. In-app notifications still work."}</p>
        <Button variant="primary" type="submit">Save</Button>
      </form>
      <form className="card" style={{ marginTop: 14 }} onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        setPasswordError("");
        try {
          await api("/api/v1/auth/change-password", { method: "POST", body: JSON.stringify({ current_password: data.get("current_password"), new_password: data.get("new_password") }) });
          toast("Password updated");
          event.currentTarget.reset();
        } catch (err) {
          setPasswordError(messageOf(err));
        }
      }}>
        <h2 style={{ marginTop: 0 }}>Password</h2>
        {passwordError ? <p className="field-error">{passwordError}</p> : null}
        <TextField label="Current password" name="current_password" type="password" required />
        <TextField label="New password" name="new_password" type="password" minLength={10} required />
        <Button type="submit">Change password</Button>
      </form>
      {settings.ai ? (
        <section className="card" style={{ marginTop: 14 }}>
          <h2 style={{ marginTop: 0 }}>AI</h2>
          {!settings.ai.configured ? <Banner tone="error">No provider key is configured. Chat and analysis will explain that, and the rest of the app keeps working.</Banner> : <p>Active provider: {settings.ai.provider}. Model: {settings.ai.model}.</p>}
          <p>This month {formatMoney(settings.ai.month_cost_usd, "USD")} of {formatMoney(settings.ai.monthly_budget_usd, "USD")}.</p>
          <p>{settings.ai.daily_requests} of {settings.ai.daily_request_limit} requests today.</p>
          <p className="muted">{settings.ai.data_sent}</p>
        </section>
      ) : null}
    </div>
  );
}
