import type { ParsedSseEvent } from "@/types/user/chat";

function dispatchBlock(
  block: string,
  onEvent: (event: ParsedSseEvent) => void,
  onError?: (error: Error) => void
): void {
  let event = "message";
  const dataLines: string[] = [];
  let hasData = false;

  for (const line of block.split("\n")) {
    if (!line || line.startsWith(":")) continue;
    const separator = line.indexOf(":");
    const field = separator === -1 ? line : line.slice(0, separator);
    let value = separator === -1 ? "" : line.slice(separator + 1);
    if (value.startsWith(" ")) value = value.slice(1);

    if (field === "event") {
      event = value;
    } else if (field === "data") {
      dataLines.push(value);
      hasData = true;
    }
  }

  if (!hasData) return;

  try {
    onEvent({ event, data: dataLines.join("\n") });
  } catch (error) {
    onError?.(error instanceof Error ? error : new Error(String(error)));
  }
}

/**
 * 增量 SSE 解析器：按空行切事件块，支持多行 data、CRLF 与心跳注释。
 * 解析失败不会中断整个流。
 */
export function createSseParser(options: {
  onEvent: (event: ParsedSseEvent) => void;
  onError?: (error: Error) => void;
}): {
  feed(chunk: Uint8Array): void;
  end(): void;
} {
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const drain = (final: boolean) => {
    buffer = buffer.replace(/\r\n?/g, "\n");
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      if (block.trim()) dispatchBlock(block, options.onEvent, options.onError);
      boundary = buffer.indexOf("\n\n");
    }
    if (final && buffer.trim()) {
      dispatchBlock(buffer, options.onEvent, options.onError);
      buffer = "";
    }
  };

  return {
    feed(chunk: Uint8Array) {
      buffer += decoder.decode(chunk, { stream: true });
      drain(false);
    },
    end() {
      buffer += decoder.decode();
      drain(true);
    },
  };
}
