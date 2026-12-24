import { describe, expect, it } from "vitest";
import { SseParser } from "../sse";

describe("SseParser", () => {
  it("parses complete events and ignores keep-alive comments", () => {
    const parser = new SseParser();
    const events = parser.push('event: progress\ndata: {"completed":1}\n\n: keep-alive\n\nevent: done\ndata: {"status":"completed"}\n\n');
    expect(events).toEqual([
      { event: "progress", data: '{"completed":1}' },
      { event: "done", data: '{"status":"completed"}' },
    ]);
  });

  it("waits for the rest of an event split across network chunks", () => {
    const parser = new SseParser();
    expect(parser.push("event: progress\ndata: {\"comp")).toEqual([]);
    expect(parser.push('leted":2}\n\n')).toEqual([{ event: "progress", data: '{"completed":2}' }]);
  });

  it("handles Windows line endings and multi-line data", () => {
    const parser = new SseParser();
    expect(parser.push("data: line one\r\ndata: line two\r\n\r\n")).toEqual([{ event: "message", data: "line one\nline two" }]);
  });
});
