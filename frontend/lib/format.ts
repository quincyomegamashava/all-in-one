export function formatMoney(amount: number | null | undefined, currency = "USD"): string {
  if (amount == null || Number.isNaN(Number(amount))) return "—";
  const formatted = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(amount));
  if (currency === "ZiG") return `ZiG ${formatted}`;
  return `$${formatted}`;
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  if (!match) return value;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function progressValue(override: number | null | undefined, completed: number, total: number): number {
  if (override != null) return Number(override);
  if (!total) return 0;
  return Math.round((1000 * completed) / total) / 10;
}

export function isOverdue(due: string | null | undefined, status: string, today: string): boolean {
  if (!due || status === "Completed") return false;
  return due.slice(0, 10) < today;
}

export function fieldError(fields: Record<string, string> | undefined, name: string): string {
  return fields?.[name] || "";
}

export function todayISO(date = new Date()): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}
