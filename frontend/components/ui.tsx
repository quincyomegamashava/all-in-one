"use client";

import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import { fieldError } from "@/lib/format";

export function Button(props: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) {
  const { variant = "ghost", className = "", ...rest } = props;
  return <button className={`btn btn-${variant} ${className}`} {...rest} />;
}

export function TextField({ label, name, error, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input name={name} aria-invalid={Boolean(error)} {...props} />
      {error ? <p className="field-error">{error}</p> : null}
    </label>
  );
}

export function AreaField({ label, error, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; error?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      <textarea rows={4} aria-invalid={Boolean(error)} {...props} />
      {error ? <p className="field-error">{error}</p> : null}
    </label>
  );
}

export function SelectField({ label, error, children, ...props }: SelectHTMLAttributes<HTMLSelectElement> & { label: string; error?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      <select aria-invalid={Boolean(error)} {...props}>{children}</select>
      {error ? <p className="field-error">{error}</p> : null}
    </label>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="modal-back" role="presentation" onMouseDown={onClose}>
      <div className="card modal" role="dialog" aria-modal="true" aria-label={title} onMouseDown={(event) => event.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <h2 style={{ margin: 0, fontFamily: "var(--font-serif)", fontSize: 24 }}>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Badge({ children, tone = "" }: { children: ReactNode; tone?: "" | "warn" | "danger" }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

export function Empty({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="card empty">
      <h3 style={{ marginBottom: 6 }}>{title}</h3>
      <p className="muted">{body}</p>
      {action}
    </div>
  );
}

export function Banner({ children, tone = "" }: { children: ReactNode; tone?: "" | "error" }) {
  return <div className={`banner ${tone}`} role={tone === "error" ? "alert" : "status"}>{children}</div>;
}

export function errorsOf(error: unknown): Record<string, string> {
  if (error && typeof error === "object" && "fields" in error) return (error as { fields: Record<string, string> }).fields || {};
  return {};
}

export function messageOf(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}

export function showField(fields: Record<string, string>, name: string) {
  return fieldError(fields, name);
}
