import type { ChatEvent } from "./api";
import { isEmotionEvent } from "./chatEmotion";

/** NDJSON processing info is optional; only a real done event completes a reply. */
export async function readChatStream(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  onEvent: (event: ChatEvent) => void,
) {
  const decoder = new TextDecoder();
  let pending = "",
    completed = false;
  const emit = (line: string) => {
    if (!line.trim()) return;
    const event = JSON.parse(line) as ChatEvent;
    if (event.type === "emotion_reference" && !isEmotionEvent(event)) return;
    if (event.type === "error") throw new Error(event.text);
    if (event.type === "done") completed = true;
    onEvent(event);
  };
  try {
    while (true) {
      const { value, done } = await reader.read();
      pending += done
        ? decoder.decode()
        : decoder.decode(value, { stream: true });
      const lines = pending.split("\n");
      pending = lines.pop() || "";
      for (const line of lines) emit(line);
      if (done) {
        emit(pending);
        break;
      }
    }
    if (!completed)
      throw new Error("연결이 끊겼습니다. 같은 메시지로 재시도해 주세요.");
  } finally {
    reader.releaseLock();
  }
}
