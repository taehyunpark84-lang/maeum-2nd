import assert from "node:assert/strict";
import test from "node:test";
import { isEmotionEvent, recentEmotionText } from "../src/services/chatEmotion";
import { replyEmotionDebugText } from "../src/services/replyEmotionDebug";
import { readChatStream } from "../src/services/chatStream";
import type { ChatEvent, EmotionReferenceEvent } from "../src/services/api";

const low: EmotionReferenceEvent = {
  type: "emotion_reference",
  session_id: "room",
  request_id: "req",
  enabled: true,
  threshold: null,
  emotion: "불안",
  confidence: 0.25,
  included: true,
  reason: "included",
  elapsed_ms: 2,
  policy: "all_scores_v2",
  scores: {
    기쁨: 0.15,
    분노: 0.15,
    상처: 0.15,
    슬픔: 0.15,
    당황: 0.15,
    불안: 0.25,
  },
  gpt_emotion: "불안",
  judgment_status: "completed",
  mismatch: false,
  clarification_required: false,
  safety_priority: false,
};
const receipt = (
  event = low,
  phase: "pending" | "done" | "failed" = "done",
) => ({ phase, enabled: true, event });

test("low-score v2 result is included and shows all six scores plus independent GPT agreement", () => {
  assert.equal(isEmotionEvent(low), true);
  const header = replyEmotionDebugText(receipt(), true)!;
  assert.match(header, /0\.2500 · 참고 포함/);
  assert.ok(!header.includes("기준 미달"));
  for (const [name, score] of Object.entries(low.scores!))
    assert.ok(header.includes(`${name} ${score.toFixed(4)}`));
  assert.match(header, /GPT 독립 판단: 불안 · 대표 감정 일치/);
  assert.match(recentEmotionText(receipt()), /6감정 점수/);
  assert.equal(replyEmotionDebugText(receipt(), false), undefined);
});

test("mismatch distinguishes planned question, completed question and failed answer", () => {
  const e = {
    ...low,
    gpt_emotion: "상처" as const,
    mismatch: true,
    clarification_required: true,
  };
  assert.equal(isEmotionEvent(e), true);
  assert.match(
    replyEmotionDebugText(receipt(e, "pending"), true)!,
    /불일치 · 확인 질문 예정/,
  );
  assert.match(
    replyEmotionDebugText(receipt(e), true)!,
    /불일치 · 감정 확인 질문/,
  );
  assert.match(
    replyEmotionDebugText(receipt(e, "failed"), true)!,
    /불일치 · 확인 질문 준비됨, 답변 실패/,
  );
});

test("urgent safety exception is explicit even when the two labels differ", () => {
  const e = {
    ...low,
    gpt_emotion: "슬픔" as const,
    mismatch: true,
    clarification_required: false,
    safety_priority: true,
  };
  assert.equal(isEmotionEvent(e), true);
  assert.match(
    replyEmotionDebugText(receipt(e), true)!,
    /안전 대응 우선, 감정 확인 질문 생략/,
  );
});

for (const status of ["timeout", "unavailable", "invalid_result"] as const)
  test(`independent judgment ${status} does not invent an emotion or comparison`, () => {
    const e = {
      ...low,
      gpt_emotion: null,
      judgment_status: status,
      mismatch: null,
      clarification_required: false,
    };
    assert.equal(isEmotionEvent(e), true);
    const text = replyEmotionDebugText(receipt(e), true)!;
    assert.match(text, /참고 포함/);
    assert.match(text, /감정 비교 미수행/);
    assert.ok(!text.includes("대표 감정 일치"));
    assert.ok(!text.includes("GPT 독립 판단: 불안"));
  });

for (const scores of [
  null,
  {},
  { ...low.scores, 기쁨: "0.15" },
  { ...low.scores, 기쁨: true },
  { ...low.scores, 기쁨: NaN },
  { ...low.scores, 기쁨: Infinity },
  { ...low.scores, 기쁨: 0.9 },
])
  test(`invalid six-score payload is rejected (${JSON.stringify(scores)})`, () => {
    assert.equal(isEmotionEvent({ ...low, scores }), false);
  });

test("inconsistent comparison flags, label, threshold or status are rejected", () => {
  for (const patch of [
    { gpt_emotion: "unknown" },
    { gpt_emotion: null },
    { judgment_status: "timeout" },
    { mismatch: true },
    { clarification_required: true },
    { safety_priority: undefined },
    { threshold: 0.7 },
    { included: false },
    { reason: "below_threshold" },
    { emotion: "상처" },
    { confidence: 0.7 },
    { policy: "unknown" },
  ])
    assert.equal(isEmotionEvent({ ...low, ...patch }), false);
});

test("unavailable classifier can carry a real independent judgment without a fabricated six-score result", () => {
  const e = {
    ...low,
    scores: null,
    emotion: null,
    confidence: null,
    included: false,
    reason: "timeout",
    mismatch: null,
  };
  assert.equal(isEmotionEvent(e), true);
  const text = replyEmotionDebugText(receipt(e), true)!;
  assert.match(text, /分析|분석 시간 초과/);
  assert.match(text, /GPT 독립 판단: 불안 · 감정 비교 미수행/);
  assert.ok(!text.includes("6감정 점수:"));
});

test("v2 processing metadata remains optional and never replaces done in NDJSON", async () => {
  const payload = new TextEncoder().encode(
    [
      low,
      { type: "delta", text: "합성 답변" },
      {
        type: "done",
        message: { id: 1, role: "assistant", text: "합성 답변", created: 0 },
      },
    ]
      .map((e) => JSON.stringify(e))
      .join("\n"),
  );
  const stream = new ReadableStream<Uint8Array>({
    start(c) {
      c.enqueue(payload);
      c.close();
    },
  });
  const observed: ChatEvent[] = [];
  await readChatStream(stream.getReader(), (e) => observed.push(e));
  assert.deepEqual(
    observed.map((e) => e.type),
    ["emotion_reference", "delta", "done"],
  );
  assert.deepEqual(observed[0], low);
  // Old server result remains readable but is not shown as v2 independent judgment.
  const {
    policy,
    scores,
    gpt_emotion,
    judgment_status,
    mismatch,
    clarification_required,
    safety_priority,
    ...legacy
  } = low;
  assert.equal(isEmotionEvent({ ...legacy, threshold: 0.7 }), true);
  assert.ok(
    !replyEmotionDebugText(
      receipt({ ...legacy, threshold: 0.7 }),
      true,
    )!.includes("GPT 독립 판단"),
  );
});
