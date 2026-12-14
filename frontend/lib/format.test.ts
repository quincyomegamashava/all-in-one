import { describe, expect, it } from "vitest";
import { fieldError, formatMoney, isOverdue, progressValue } from "./format";

describe("format helpers", () => {
  it("formats USD and ZiG", () => {
    expect(formatMoney(1200, "USD")).toBe("$1,200.00");
    expect(formatMoney(85.5, "ZiG")).toBe("ZiG 85.50");
    expect(formatMoney(null, "USD")).toBe("—");
  });

  it("uses a manual progress override, otherwise completed tasks", () => {
    expect(progressValue(40, 1, 2)).toBe(40);
    expect(progressValue(null, 1, 2)).toBe(50);
    expect(progressValue(null, 0, 0)).toBe(0);
  });

  it("marks a task overdue only before today and before completion", () => {
    expect(isOverdue("2026-12-01", "To Do", "2026-12-14")).toBe(true);
    expect(isOverdue("2026-12-20", "To Do", "2026-12-14")).toBe(false);
    expect(isOverdue("2026-12-01", "Completed", "2026-12-14")).toBe(false);
  });

  it("reads a validation message for the matching field", () => {
    expect(fieldError({ name: "Enter a name." }, "name")).toBe("Enter a name.");
    expect(fieldError({ name: "Enter a name." }, "title")).toBe("");
  });
});
