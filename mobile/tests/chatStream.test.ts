import assert from "node:assert/strict";
import test from "node:test";
import { readChatStream } from "../src/services/chatStream";
import type { ChatEvent } from "../src/services/api";
const emotion = {
  type: "emotion_reference",
  session_id: "s",
  request_id: "r",
  enabled: true,
  threshold: 0.7,
  emotion: "불안",
  confidence: 0.7,
  included: true,
  reason: "included",
  elapsed_ms: 1,
};
function reader(events: unknown[], chunked = false) {
  const bytes = new TextEncoder().encode(
    events.map((e) => JSON.stringify(e)).join("\n"),
  );
  return new ReadableStream<Uint8Array>({
    start(controller) {
      if (chunked)
        for (const byte of bytes) controller.enqueue(new Uint8Array([byte]));
      else controller.enqueue(bytes);
      controller.close();
    },
  }).getReader();
}
test("emotion event cannot replace done; missing done rejects and preserves observed information", async () => {
  const observed: ChatEvent[] = [];
  await assert.rejects(
    readChatStream(reader([emotion]), (e) => observed.push(e)),
    /연결이 끊겼습니다/,
  );
  assert.equal(observed[0].type, "emotion_reference");
});
test("UTF-8 chunk boundaries and optional emotion event leave delta/done behavior unchanged", async () => {
  const events: ChatEvent[] = [];
  await readChatStream(
    reader(
      [
        emotion,
        { type: "delta", text: "한국어 답변" },
        {
          type: "done",
          message: {
            id: 1,
            text: "한국어 답변",
            role: "assistant",
            created: 0,
          },
        },
      ],
      true,
    ),
    (e) => events.push(e),
  );
  assert.deepEqual(
    events.map((e) => e.type),
    ["emotion_reference", "delta", "done"],
  );
  assert.equal(events[1].type === "delta" && events[1].text, "한국어 답변");
});
test("malformed emotion info is ignored; old servers without info still complete", async () => {
  const events: ChatEvent[] = [];
  await readChatStream(
    reader([{ ...emotion, enabled: "true" }, { type: "done" }]),
    (e) => events.push(e),
  );
  assert.deepEqual(
    events.map((e) => e.type),
    ["done"],
  );
});
test("GPT failure after prepared reference rejects instead of reporting success", async () => {
  const events: ChatEvent[] = [];
  await assert.rejects(
    readChatStream(
      reader([emotion, { type: "error", text: "SDK failed" }]),
      (e) => events.push(e),
    ),
    /SDK failed/,
  );
  assert.deepEqual(
    events.map((e) => e.type),
    ["emotion_reference"],
  );
});
