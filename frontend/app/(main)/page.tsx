"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Banner } from "@/components/ui";

type Summary = {
  active_projects: number;
  completed_projects: number;
  pending_tasks: number;
  overdue_tasks: number;
  weekly_tasks_completed: number;
  upcoming_deadlines: { id: string; title: string; due_date: string; kind: string; project_name?: string }[];
  project_progress: { id: string; name: string; progress: number; status: string }[];
  task_status_counts: Record<string, number>;
  recent_activity: { id: string; action: string; entity_type: string; created_at: string }[];
  ai_recommendations: { id: string; summary: string; entity_id: string; feature: string }[];
  briefing: { priorities_today: string[]; needs_attention: string[]; deadlines: string[]; source: string };
};

export default function DashboardPage() {
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Summary>("/api/v1/dashboard/summary").then(setData).catch((err) => setError(err.message));
  }, []);

  if (error) return <Banner tone="error">{error}</Banner>;
  if (!data) return <p className="muted">Loading the overview…</p>;
  const chart = Object.entries(data.task_status_counts).map(([name, value]) => ({ name, value }));
  const stats = [
    ["Active projects", data.active_projects],
    ["Completed projects", data.completed_projects],
    ["Pending tasks", data.pending_tasks],
    ["Overdue tasks", data.overdue_tasks],
  ];

  return (
    <div>
      <h1 className="page-title">Overview</h1>
      <p className="muted">{data.weekly_tasks_completed} {data.weekly_tasks_completed === 1 ? "task" : "tasks"} completed this week. Counts come from your database.</p>
      <div className="grid-stats" style={{ marginTop: 16 }}>
        {stats.map(([label, value]) => (
          <article key={String(label)} className="card">
            <div className="muted">{label}</div>
            <div className="stat-value">{value}</div>
          </article>
        ))}
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 14, marginTop: 14 }}>
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Task status</h2>
          <div style={{ height: 220 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart}>
                <XAxis dataKey="name" interval={0} angle={-20} textAnchor="end" height={56} tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} domain={[0, (max: number) => Math.max(1, Math.ceil(max))]} />
                <Tooltip />
                <Bar dataKey="value" fill="#0f6e56" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Today</h2>
          {data.briefing.priorities_today.length === 0 && data.briefing.needs_attention.length === 0 ? <p className="muted">Nothing is overdue or due today.</p> : null}
          <ul>{data.briefing.needs_attention.map((item) => <li key={item}>{item}</li>)}</ul>
          <ul>{data.briefing.priorities_today.map((item) => <li key={item}>{item}</li>)}</ul>
        </section>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 14, marginTop: 14 }}>
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Deadlines, next 7 days</h2>
          {data.upcoming_deadlines.length === 0 ? <p className="muted">No deadlines in the next week.</p> : (
            <div className="list">{data.upcoming_deadlines.map((item) => (
              <div key={`${item.kind}-${item.id}`}><strong>{item.title}</strong><div className="muted">{formatDate(item.due_date)}{item.project_name ? ` · ${item.project_name}` : ""}</div></div>
            ))}</div>
          )}
        </section>
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Project progress</h2>
          {data.project_progress.length === 0 ? <p className="muted">No open projects yet.</p> : data.project_progress.map((project) => (
            <Link key={project.id} href={`/projects/${project.id}`} style={{ display: "block", marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}><span>{project.name}</span><span>{project.progress}%</span></div>
              <div className="progress" aria-label={`${project.name} progress`}><span style={{ width: `${Math.min(project.progress, 100)}%` }} /></div>
            </Link>
          ))}
        </section>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 14, marginTop: 14 }}>
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Recent activity</h2>
          {data.recent_activity.length === 0 ? <p className="muted">No activity yet.</p> : data.recent_activity.map((item) => (
            <div key={item.id} style={{ marginBottom: 8 }}>{item.action.replaceAll("_", " ")} {item.entity_type}<div className="muted">{formatDate(item.created_at)}</div></div>
          ))}
        </section>
        <section className="card">
          <h2 style={{ marginTop: 0 }}>AI recommendations</h2>
          {data.ai_recommendations.length === 0 ? <p className="muted">Analyse a project to save a recommendation here.</p> : data.ai_recommendations.map((item) => (
            <Link key={item.id} href={`/projects/${item.entity_id}`} style={{ display: "block", marginBottom: 10 }}>{item.summary}</Link>
          ))}
        </section>
      </div>
    </div>
  );
}
