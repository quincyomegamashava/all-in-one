"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatDate, isOverdue, todayISO } from "@/lib/format";
import { Badge, Button, Empty, Modal, SelectField, TextField, AreaField, messageOf, errorsOf, showField } from "@/components/ui";
import { useAuth, useToast } from "@/components/providers";

type Task = {
  id: string; title: string; status: string; priority: string; due_date: string | null; project_id: string | null;
  project_name?: string | null; tags: string[]; can_edit: boolean; description: string; notes: string; estimate_minutes: number | null;
};
const statuses = ["To Do", "In Progress", "Under Review", "Completed"];

export default function TasksPage() {
  const toast = useToast();
  const { user } = useAuth();
  const [items, setItems] = useState<Task[]>([]);
  const [projects, setProjects] = useState<{ id: string; name: string }[]>([]);
  const [view, setView] = useState<"list" | "board">("list");
  const [filters, setFilters] = useState({ q: "", status: "", priority: "", project_id: "", overdue: false, sort: "due_date" });
  const [open, setOpen] = useState(false);
  const [fields, setFields] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const today = todayISO();

  function load() {
    const params = new URLSearchParams({ page_size: "100", sort: filters.sort });
    if (filters.q) params.set("q", filters.q);
    if (filters.status) params.set("status", filters.status);
    if (filters.priority) params.set("priority", filters.priority);
    if (filters.project_id) params.set("project_id", filters.project_id);
    if (filters.overdue) params.set("overdue", "true");
    api<{ items: Task[] }>(`/api/v1/tasks?${params}`).then((data) => setItems(data.items)).catch((err) => setError(messageOf(err)));
  }
  useEffect(() => { load(); }, [filters]);
  useEffect(() => { api<{ items: { id: string; name: string }[] }>("/api/v1/projects?page_size=100").then((data) => setProjects(data.items)).catch(() => undefined); }, []);

  async function changeStatus(task: Task, status: string) {
    await api(`/api/v1/tasks/${task.id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
    toast("Status updated");
    load();
  }

  async function create(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setFields({});
    try {
      await api("/api/v1/tasks", {
        method: "POST",
        body: JSON.stringify({
          title: data.get("title"),
          description: data.get("description") || "",
          notes: data.get("notes") || "",
          project_id: data.get("project_id") || null,
          priority: data.get("priority"),
          status: data.get("status"),
          start_date: data.get("start_date") || null,
          due_date: data.get("due_date") || null,
          estimate_minutes: data.get("estimate_minutes") ? Number(data.get("estimate_minutes")) : null,
          tags: String(data.get("tags") || "").split(",").map((tag) => tag.trim()).filter(Boolean),
        }),
      });
      setOpen(false);
      toast("Task created");
      load();
    } catch (err) {
      setFields(errorsOf(err));
    }
  }

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "end" }}>
        <div>
          <h1 className="page-title">Tasks</h1>
          <p className="muted">List or board. Move a card with the status menu. Drag and drop comes later.</p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <Button onClick={() => setView(view === "list" ? "board" : "list")}>{view === "list" ? "Board" : "List"}</Button>
          {user?.role !== "client" ? <Button variant="primary" onClick={() => setOpen(true)}>New task</Button> : null}
        </div>
      </div>
      <div className="filters">
        <input aria-label="Search tasks" placeholder="Search" value={filters.q} onChange={(event) => setFilters({ ...filters, q: event.target.value })} />
        <select aria-label="Status filter" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}><option value="">Any status</option>{statuses.map((status) => <option key={status}>{status}</option>)}</select>
        <select aria-label="Priority filter" value={filters.priority} onChange={(event) => setFilters({ ...filters, priority: event.target.value })}><option value="">Any priority</option>{["Low", "Medium", "High", "Critical"].map((priority) => <option key={priority}>{priority}</option>)}</select>
        <select aria-label="Project filter" value={filters.project_id} onChange={(event) => setFilters({ ...filters, project_id: event.target.value })}><option value="">Any project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select>
        <select aria-label="Sort" value={filters.sort} onChange={(event) => setFilters({ ...filters, sort: event.target.value })}>
          <option value="due_date">Due date</option>
          <option value="-priority">Priority</option>
          <option value="title">Title</option>
          <option value="-created_at">Newest</option>
        </select>
        <label style={{ display: "flex", alignItems: "center", gap: 6 }}><input type="checkbox" checked={filters.overdue} onChange={(event) => setFilters({ ...filters, overdue: event.target.checked })} /> Overdue</label>
      </div>
      {error ? <p className="field-error">{error}</p> : null}
      {items.length === 0 ? <Empty title="No tasks match" body="Create a task or clear a filter." /> : null}
      {view === "list" && items.length > 0 ? (
        <div className="list">
          {items.map((task) => (
            <article key={task.id} className="card">
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
                <strong>{task.title}</strong>
                <span>
                  <Badge tone={isOverdue(task.due_date, task.status, today) ? "danger" : ""}>{isOverdue(task.due_date, task.status, today) ? "Overdue" : task.status}</Badge>
                  <Badge tone={task.priority === "High" || task.priority === "Critical" ? "warn" : ""}>{task.priority}</Badge>
                </span>
              </div>
              <div className="muted">{task.project_name || "Standalone"} · due {formatDate(task.due_date)} {task.tags.length ? `· ${task.tags.join(", ")}` : ""}</div>
              {task.can_edit ? <label className="field" style={{ marginTop: 8 }}><span>Status</span><select aria-label={`Status for ${task.title}`} value={task.status} onChange={(event) => changeStatus(task, event.target.value)}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label> : null}
            </article>
          ))}
        </div>
      ) : null}
      {view === "board" && items.length > 0 ? (
        <div className="kanban">
          {statuses.map((status) => (
            <section key={status} className="card">
              <h2 style={{ fontSize: 16 }}>{status}</h2>
              {items.filter((task) => task.status === status).map((task) => (
                <article key={task.id} className="task-card" style={{ borderTop: "1px solid var(--line)", paddingTop: 8, marginTop: 8 }}>
                  <strong>{task.title}</strong>
                  <div className="muted">{formatDate(task.due_date)}</div>
                  {task.can_edit ? <select aria-label={`Move ${task.title}`} value={task.status} onChange={(event) => changeStatus(task, event.target.value)}>{statuses.map((option) => <option key={option}>{option}</option>)}</select> : <div>{task.status}</div>}
                </article>
              ))}
            </section>
          ))}
        </div>
      ) : null}
      {open ? (
        <Modal title="New task" onClose={() => setOpen(false)}>
          <form onSubmit={create}>
            <TextField label="Title" name="title" error={showField(fields, "title")} required />
            <AreaField label="Description" name="description" />
            <AreaField label="Notes" name="notes" />
            <div className="form-grid">
              <SelectField label="Project" name="project_id"><option value="">Standalone</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</SelectField>
              <SelectField label="Priority" name="priority" defaultValue="Medium">{["Low", "Medium", "High", "Critical"].map((priority) => <option key={priority}>{priority}</option>)}</SelectField>
              <SelectField label="Status" name="status" defaultValue="To Do">{statuses.map((status) => <option key={status}>{status}</option>)}</SelectField>
              <TextField label="Estimate (minutes)" name="estimate_minutes" type="number" min="0" />
              <TextField label="Start" name="start_date" type="date" />
              <TextField label="Due" name="due_date" type="date" error={showField(fields, "due_date")} />
            </div>
            <TextField label="Tags, comma separated" name="tags" />
            <Button variant="primary" type="submit">Create task</Button>
          </form>
        </Modal>
      ) : null}
    </div>
  );
}
