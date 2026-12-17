export interface SSEEvent {
  event: string;
  data: string;
}

/**
 * Incremental Server-Sent Events parser. Network chunks can split an event
 * anywhere, so text is buffered until a blank line ends each event.
 */
export function createSSEParser(onEvent: (e: SSEEvent) => void) {
  let buffer = "";

  const emit = (block: string) => {
    let event = "message";
    const data: string[] = [];
    for (const raw of block.split("\n")) {
      const line = raw.endsWith("\r") ? raw.slice(0, -1) : raw;
      if (!line || line.startsWith(":")) continue;
      const idx = line.indexOf(":");
      const field = idx === -1 ? line : line.slice(0, idx);
      let value = idx === -1 ? "" : line.slice(idx + 1);
      if (value.startsWith(" ")) value = value.slice(1);
      if (field === "event") event = value;
      else if (field === "data") data.push(value);
    }
    if (data.length) onEvent({ event, data: data.join("\n") });
  };

  return {
    push(chunk: string) {
      buffer += chunk.replace(/\r\n/g, "\n");
      let end: number;
      while ((end = buffer.indexOf("\n\n")) !== -1) {
        emit(buffer.slice(0, end));
        buffer = buffer.slice(end + 2);
      }
    },
    flush() {
      if (buffer.trim()) emit(buffer);
      buffer = "";
    },
  };
}
