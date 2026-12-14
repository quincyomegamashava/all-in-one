"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { AreaField, Badge, Banner, Button, SelectField, TextField, messageOf } from "@/components/ui";
import { useAuth, useToast } from "@/components/providers";

type Project = {
  id: string; name: string; description: string; status: string; priority: string; progress: number;
  budget: number | null; currency: string; tax_rate: number | null; objectives: string; expected_outcomes: string;
  start_date: string | null; target_date: string | null; progress_override: number | null; archived_at: string | null;
  permissions: { can_edit: boolean; can_delete: boolean; can_comment: boolean; can_manage_members: boolean; can_use_ai: boolean; can_view_notes: boolean; can_view_financials: boolean };
};
type Rec = { id: string; output: Record<string, unknown>; output_text: string; summary?: string };

export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const toast = useToast();
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [tasks, setTasks] = useState<{ id: string; title: string; status: string; due_date: string | null }[]>([]);
  const [notes, setNotes] = useState<{ id: string; body: string }[]>([]);
  const [milestones, setMilestones] = useState<{ id: string; title: string; due_date: string | null; status: string }[]>([]);
  const [comments, setComments] = useState<{ id: string; body: string; author_name: string }[]>([]);
  const [activity, setActivity] = useState<{ id: string; action: string; entity_type: string; created_at: string }[]>([]);
  const [analysis, setAnalysis] = useState<Rec | null>(null);
  const [editText, setEditText] = useState("");
  const [note, setNote] = useState("");
  const [comment, setComment] = useState("");
  const [milestone, setMilestone] = useState("");
  const [members, setMembers] = useState<{ user_id: string; name: string; access: string }[]>([]);
  const [people, setPeople] = useState<{ id: string; name: string; role: string }[]>([]);
  const [shareId, setShareId] = useState("");
  const [aiError, setAiError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const item = await api<Project>(`/api/v1/projects/${params.id}`);
      setProject(item);
      const taskData = await api<{ items: typeof tasks }>(`/api/v1/tasks?project_id=${params.id}&page_size=100`);
      setTasks(taskData.items);
      setComments((await api<{ items: typeof comments }>(`/api/v1/projects/${params.id}/comments`)).items);
      setMilestones((await api<{ items: typeof milestones }>(`/api/v1/projects/${params.id}/milestones`)).items);
      setActivity((await api<{ items: typeof activity }>(`/api/v1/projects/${params.id}/activity`)).items);
      if (item.permissions.can_view_notes) setNotes((await api<{ items: typeof notes }>(`/api/v1/projects/${params.id}/notes`)).items);
      if (item.permissions.can_manage_members) {
        setMembers((await api<{ items: typeof members }>(`/api/v1/projects/${params.id}/members`)).items);
        setPeople((await api<{ items: typeof people }>("/api/v1/users")).items);
      }
      if (item.permissions.can_use_ai) {
        const recs = await api<{ items: Rec[] }>(`/api/v1/ai/recommendations?entity_type=project&entity_id=${params.id}`);
        setAnalysis(recs.items[0] || null);
        setEditText(recs.items[0]?.output_text || "");
      }
    } catch (err) {
      setError(messageOf(err));
    }
  }
  useEffect(() => { load(); }, [params.id]);

  async function analyse() {
    setBusy(true);
    setAiError("");
    try {
      const rec = await api<Rec>("/api/v1/ai/features/analyse-project", { method: "POST", body: JSON.stringify({ entity_type: "project", entity_id: params.id }) });
      setAnalysis(rec);
      setEditText(rec.output_text);
      toast("Analysis saved");
      await load();
    } catch (err) {
      setAiError(err instanceof ApiError ? err.message : messageOf(err));
    } finally {
      setBusy(false);
    }
  }

  if (error) return <Banner tone="error">{error}</Banner>;
  if (!project) return <p className="muted">Loading project…</p>;
  const output = (analysis?.output || {}) as { summary?: string; feasibility?: { score: number; reasons: string[] }; complexity?: { level: string; reasons: string[] }; risks?: { risk: string; likelihood: string; mitigation: string }[]; phases?: { name: string; goals: string[]; tasks: string[] }[] };

  return (
    <div>
      <p className="muted"><Link href="/projects">Projects</Link></p>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <h1 className="page-title">{project.name}</h1>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {project.permissions.can_edit ? <Button onClick={async () => { await api(`/api/v1/projects/${project.id}/${project.archived_at ? "restore" : "archive"}`, { method: "POST" }); toast(project.archived_at ? "Restored" : "Archived"); load(); }}>{project.archived_at ? "Restore" : "Archive"}</Button> : null}
          {project.permissions.can_delete ? <Button variant="danger" onClick={async () => { if (!confirm("Delete this project? It stays in the database but leaves the lists.")) return; await api(`/api/v1/projects/${project.id}`, { method: "DELETE" }); router.push("/projects"); }}>Delete</Button> : null}
        </div>
      </div>
      <p><Badge>{project.status}</Badge> <Badge tone="warn">{project.priority}</Badge> {project.archived_at ? <Badge>Archived</Badge> : null}</p>
      <p>{project.description}</p>
      <div className="progress" style={{ maxWidth: 420 }}><span style={{ width: `${Math.min(project.progress, 100)}%` }} /></div>
      <p className="muted">{project.progress}% complete · {formatDate(project.start_date)} → {formatDate(project.target_date)}</p>
      {project.permissions.can_view_financials ? <p>Budget {formatMoney(project.budget, project.currency)}{project.tax_rate != null ? ` · VAT ${project.tax_rate}%` : ""}</p> : null}
      {project.permissions.can_edit ? (
        <form key={`${project.status}-${project.priority}-${project.progress_override ?? ""}`} className="card" style={{ marginTop: 12 }} onSubmit={async (event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          const override = String(data.get("progress_override") || "");
          await api(`/api/v1/projects/${project.id}`, { method: "PATCH", body: JSON.stringify({ status: data.get("status"), priority: data.get("priority"), progress_override: override === "" ? null : Number(override), clear_progress_override: override === "" }) });
          toast("Project updated");
          load();
        }}>
          <div className="form-grid">
            <SelectField label="Status" name="status" defaultValue={project.status}>{["Idea", "Planning", "Active", "On Hold", "Completed", "Cancelled"].map((status) => <option key={status}>{status}</option>)}</SelectField>
            <SelectField label="Priority" name="priority" defaultValue={project.priority}>{["Low", "Medium", "High", "Critical"].map((priority) => <option key={priority}>{priority}</option>)}</SelectField>
            <TextField label="Progress override % (blank uses tasks)" name="progress_override" type="number" min="0" max="100" defaultValue={project.progress_override ?? ""} />
          </div>
          <Button variant="primary" type="submit">Save changes</Button>
        </form>
      ) : null}
      <section style={{ marginTop: 18 }}>
        <h2>Objectives</h2>
        <p>{project.objectives || "None yet."}</p>
        <h2>Expected outcomes</h2>
        <p>{project.expected_outcomes || "None yet."}</p>
      </section>
      <section className="card" style={{ marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Tasks</h2>
        {tasks.length === 0 ? <p className="muted">No tasks on this project.</p> : tasks.map((task) => <div key={task.id}><Link href="/tasks">{task.title}</Link> · {task.status} · {formatDate(task.due_date)}</div>)}
      </section>
      <section className="card" style={{ marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Milestones</h2>
        {milestones.map((item) => <div key={item.id}>{item.title} · {item.status} · {formatDate(item.due_date)}</div>)}
        {project.permissions.can_edit ? (
          <form onSubmit={async (event) => { event.preventDefault(); await api(`/api/v1/projects/${project.id}/milestones`, { method: "POST", body: JSON.stringify({ title: milestone }) }); setMilestone(""); load(); }} style={{ display: "flex", gap: 8, marginTop: 8 }}>
            <input aria-label="Milestone title" value={milestone} onChange={(event) => setMilestone(event.target.value)} placeholder="Milestone" style={{ flex: 1, border: "1px solid var(--line)", borderRadius: 12, padding: 8, background: "var(--bg)" }} />
            <Button type="submit">Add</Button>
          </form>
        ) : null}
      </section>
      {project.permissions.can_view_notes ? (
        <section className="card" style={{ marginTop: 14 }}>
          <h2 style={{ marginTop: 0 }}>Internal notes</h2>
          {notes.map((item) => <p key={item.id}>{item.body}</p>)}
          {project.permissions.can_edit ? <form onSubmit={async (event) => { event.preventDefault(); await api(`/api/v1/projects/${project.id}/notes`, { method: "POST", body: JSON.stringify({ body: note }) }); setNote(""); load(); }}><AreaField label="Add a note" value={note} onChange={(event) => setNote(event.target.value)} /><Button type="submit">Save note</Button></form> : null}
        </section>
      ) : null}
      {project.permissions.can_manage_members && user?.role === "admin" ? (
        <section className="card" style={{ marginTop: 14 }}>
          <h2 style={{ marginTop: 0 }}>Sharing</h2>
          {members.map((member) => (
            <div key={member.user_id} style={{ display: "flex", justifyContent: "space-between" }}>
              <span>{member.name} · {member.access}</span>
              <button className="icon-btn" onClick={async () => { await api(`/api/v1/projects/${project.id}/members/${member.user_id}`, { method: "DELETE" }); load(); }}>Remove</button>
            </div>
          ))}
          <form onSubmit={async (event) => {
            event.preventDefault();
            const person = people.find((item) => item.id === shareId);
            if (!person) return;
            await api(`/api/v1/projects/${project.id}/members`, { method: "POST", body: JSON.stringify({ user_id: person.id, access: person.role === "client" ? "client" : "staff" }) });
            toast("Project shared");
            load();
          }} style={{ display: "flex", gap: 8, marginTop: 8 }}>
            <select aria-label="Person to share with" value={shareId} onChange={(event) => setShareId(event.target.value)} style={{ flex: 1 }}>
              <option value="">Choose a person</option>
              {people.filter((person) => person.id !== user?.id).map((person) => <option key={person.id} value={person.id}>{person.name} ({person.role})</option>)}
            </select>
            <Button type="submit">Share</Button>
          </form>
        </section>
      ) : null}
      <section className="card" style={{ marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Comments</h2>
        {comments.map((item) => <p key={item.id}><strong>{item.author_name}</strong> {item.body}</p>)}
        {project.permissions.can_comment ? <form onSubmit={async (event) => { event.preventDefault(); await api(`/api/v1/projects/${project.id}/comments`, { method: "POST", body: JSON.stringify({ body: comment }) }); setComment(""); load(); }}><AreaField label="Comment" value={comment} onChange={(event) => setComment(event.target.value)} /><Button type="submit">Post comment</Button></form> : null}
      </section>
      {project.permissions.can_use_ai ? (
        <section className="card" style={{ marginTop: 14 }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
            <h2 style={{ marginTop: 0 }}>Analyse with AI</h2>
            <Button variant="primary" disabled={busy} onClick={analyse}>{busy ? "Analysing…" : "Analyse project with AI"}</Button>
          </div>
          {aiError ? <Banner tone="error">{aiError} The rest of the project is unchanged.</Banner> : null}
          {!analysis && !aiError ? <p className="muted">A saved analysis stays on this project after you reload.</p> : null}
          {output.summary ? (
            <div>
              <p>{output.summary}</p>
              {output.feasibility ? <p>Feasibility {output.feasibility.score}/10. {output.feasibility.reasons?.join(" ")}</p> : null}
              {output.complexity ? <p>Complexity {output.complexity.level}. {output.complexity.reasons?.join(" ")}</p> : null}
              {output.risks?.map((risk) => <p key={risk.risk}>{risk.risk} ({risk.likelihood}): {risk.mitigation}</p>)}
              <AreaField label="Editable text" rows={10} value={editText} onChange={(event) => setEditText(event.target.value)} />
              <Button onClick={async () => { await api(`/api/v1/ai/recommendations/${analysis?.id}`, { method: "PATCH", body: JSON.stringify({ output_text: editText }) }); toast("Recommendation saved"); }}>Save edits</Button>
            </div>
          ) : null}
        </section>
      ) : null}
      <section className="card" style={{ marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Activity</h2>
        {activity.length === 0 ? <p className="muted">No activity yet.</p> : activity.map((item) => <div key={item.id}>{item.action} {item.entity_type} · {formatDate(item.created_at)}</div>)}
      </section>
    </div>
  );
}
