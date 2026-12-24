import { describe, expect, it, vi } from "vitest";

vi.mock("../supabase", () => ({ getSupabase: () => ({ auth: { getSession: async () => ({ data: { session: null } }) } }) }));
const { errorMessageFrom } = await import("../api");

describe("errorMessageFrom", () => {
  it("uses FastAPI's string detail as-is", () => {
    expect(errorMessageFrom(404, { detail: "Target not found" })).toBe("Target not found");
  });

  it("turns a validation error into 'field: message'", () => {
    const body = { detail: [{ loc: ["body", "base_url"], msg: "Value error, base_url is required for provider 'ollama'" }] };
    expect(errorMessageFrom(422, body)).toBe("base_url: base_url is required for provider 'ollama'");
  });

  it("explains expired sessions and server errors in plain words", () => {
    expect(errorMessageFrom(401, null)).toMatch(/session has expired/);
    expect(errorMessageFrom(503, "not json")).toMatch(/server hit an error/);
  });
});
