"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { Badge, Button, Empty, Modal, SelectField, TextField, AreaField, messageOf, errorsOf, showField } from "@/components/ui";
import { useToast } from "@/components/providers";

type Project = {
  id: string; name: string; status: string; priority: string; progress: number; currency: string;
  budget: number | null; target_date: string | null; category_name?: string | null;
};
type Category = { id: string; name: string; colour: string };

const empty = { name: "", description: "", status: "Idea", priority: "Medium", currency: "USD", budget: "", tax_rate: "", category_id: "", start_date: "", target_date: "", objectives: "", expected_outcomes: "" };

export default function ProjectsPage() {
  const router = useRouter();
  const toast = useToast();
  const [items, setItems] = useState<Project[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [q, setQ] = useState("");
  const [archived, setArchived] = useState("false");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(empty);
  const [fields, setFields] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  function load() {
    api<{ items: Project[] }>(`/api/v1/projects?q=${encodeURIComponent(q)}&archived=${archived}`).then((data) => setItems(data.items)).catch((err) => setError(messageOf(err)));
  }
  useEffect(() => { load(); api<{ items: Category[] }>("/api/v1/project-categories").then((data) => setCategories(data.items)).catch(() => undefined); }, [q, archived]);

  function set<K extends keyof typeof form>(key: K, value: string) { setForm((current) => ({ ...current, [key]: value })); }

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setFields({});
    try {
      const created = await api<Project>("/api/v1/projects", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          category_id: form.category_id || null,
          budget: form.budget === "" ? null : Number(form.budget),
          tax_rate: form.tax_rate === "" ? null : Number(form.tax_rate),
          start_date: form.start_date || null,
          target_date: form.target_date || null,
        }),
      });
      toast("Project created");
      router.push(`/projects/${created.id}`);
    } catch (err) {
      setFields(errorsOf(err));
      if (!(err instanceof ApiError) || !Object.keys(err.fields).length) setError(messageOf(err));
    }
  }

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "end" }}>
        <div>
          <h1 className="page-title">Projects</h1>
          <p className="muted">Ideas through to delivery, with progress from the tasks inside them.</p>
        </div>
        <Button variant="primary" onClick={() => setOpen(true)}>New project</Button>
      </div>
      <div className="filters">
        <input aria-label="Search projects" placeholder="Search" value={q} onChange={(event) => setQ(event.target.value)} />
        <select aria-label="Archive filter" value={archived} onChange={(event) => setArchived(event.target.value)}>
          <option value="false">Active list</option>
          <option value="true">Archived</option>
          <option value="all">All</option>
        </select>
      </div>
      {error ? <p className="field-error">{error}</p> : null}
      {items.length === 0 ? <Empty title="No projects yet" body="Create the first one, or switch the archive filter." /> : (
        <div className="list">
          {items.map((project) => (
            <Link key={project.id} href={`/projects/${project.id}`} className="card row-link">
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                <strong>{project.name}</strong>
                <span><Badge>{project.status}</Badge> <Badge tone={project.priority === "Critical" || project.priority === "High" ? "warn" : ""}>{project.priority}</Badge></span>
              </div>
              <div className="muted" style={{ margin: "6px 0" }}>{project.category_name || "Uncategorised"} · target {formatDate(project.target_date)} · {formatMoney(project.budget, project.currency)}</div>
              <div className="progress" aria-label={`${project.name} ${project.progress}%`}><span style={{ width: `${Math.min(project.progress, 100)}%` }} /></div>
            </Link>
          ))}
        </div>
      )}
      {open ? (
        <Modal title="New project" onClose={() => setOpen(false)}>
          <form onSubmit={create}>
            <TextField label="Name" value={form.name} onChange={(event) => set("name", event.target.value)} error={showField(fields, "name")} required />
            <AreaField label="Description" value={form.description} onChange={(event) => set("description", event.target.value)} />
            <div className="form-grid">
              <SelectField label="Status" value={form.status} onChange={(event) => set("status", event.target.value)}>
                {["Idea", "Planning", "Active", "On Hold", "Completed", "Cancelled"].map((status) => <option key={status}>{status}</option>)}
              </SelectField>
              <SelectField label="Priority" value={form.priority} onChange={(event) => set("priority", event.target.value)}>
                {["Low", "Medium", "High", "Critical"].map((priority) => <option key={priority}>{priority}</option>)}
              </SelectField>
              <SelectField label="Category" value={form.category_id} onChange={(event) => set("category_id", event.target.value)} error={showField(fields, "category_id")}>
                <option value="">None</option>
                {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
              </SelectField>
              <SelectField label="Currency" value={form.currency} onChange={(event) => set("currency", event.target.value)}>
                <option>USD</option>
                <option>ZiG</option>
              </SelectField>
              <TextField label="Budget" type="number" min="0" step="0.01" value={form.budget} onChange={(event) => set("budget", event.target.value)} />
              <TextField label="VAT / tax % (optional)" type="number" min="0" max="100" step="0.01" value={form.tax_rate} onChange={(event) => set("tax_rate", event.target.value)} error={showField(fields, "tax_rate")} />
              <TextField label="Start" type="date" value={form.start_date} onChange={(event) => set("start_date", event.target.value)} />
              <TextField label="Target" type="date" value={form.target_date} onChange={(event) => set("target_date", event.target.value)} error={showField(fields, "target_date")} />
            </div>
            <AreaField label="Objectives" value={form.objectives} onChange={(event) => set("objectives", event.target.value)} />
            <AreaField label="Expected outcomes" value={form.expected_outcomes} onChange={(event) => set("expected_outcomes", event.target.value)} />
            <Button variant="primary" type="submit">Create project</Button>
          </form>
        </Modal>
      ) : null}
    </div>
  );
}
