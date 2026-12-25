import { describe, expect, it } from "vitest";
import worker from "./index.ts";

const get = (path: string) =>
  worker.fetch(new Request(`https://bantam-sql.test${path}`));

describe("worker", () => {
  it("answers the health path", async () => {
    const response = get("/api/health");

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ status: "ok" });
  });

  it("answers any other API path with 404", async () => {
    const response = get("/api/sql");

    expect(response.status).toBe(404);
    expect(await response.json()).toEqual({ error: "not found" });
  });
});
