import { describe, expect, it } from "vitest";
import { createSSEParser, type SSEEvent } from "./sse";

function collect(chunks: string[]): SSEEvent[] {
  const events: SSEEvent[] = [];
  const parser = createSSEParser((e) => events.push(e));
  chunks.forEach((c) => parser.push(c));
  parser.flush();
  return events;
}

describe("createSSEParser", () => {
  it("parses whole events", () => {
    const events = collect(['event: delta\ndata: {"text":"Hi"}\n\nevent: done\ndata: {"mode":"llm"}\n\n']);
    expect(events).toEqual([
      { event: "delta", data: '{"text":"Hi"}' },
      { event: "done", data: '{"mode":"llm"}' },
    ]);
  });

  it("handles events split across network chunks", () => {
    const events = collect(["event: del", 'ta\ndata: {"te', 'xt":"Hello"}\n', "\nevent: done\ndata: {}\n\n"]);
    expect(events.map((e) => e.event)).toEqual(["delta", "done"]);
    expect(JSON.parse(events[0].data)).toEqual({ text: "Hello" });
  });

  it("supports CRLF, comments, multi-line data and a missing final blank line", () => {
    const events = collect([": keep-alive\r\n\r\ndata: line one\r\ndata: line two\r\n\r\nevent: last\ndata: x"]);
    expect(events).toEqual([
      { event: "message", data: "line one\nline two" },
      { event: "last", data: "x" },
    ]);
  });
});
