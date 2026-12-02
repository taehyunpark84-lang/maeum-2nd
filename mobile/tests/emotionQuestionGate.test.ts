import assert from "node:assert/strict";
import test from "node:test";
import type { EmotionReferenceEvent } from "../src/services/api";
import { isEmotionEvent, recentEmotionText } from "../src/services/chatEmotion";
import { replyEmotionDebugText } from "../src/services/replyEmotionDebug";

const base: EmotionReferenceEvent = {
  type: "emotion_reference",
  session_id: "s",
  request_id: "r",
  enabled: true,
  threshold: null,
  emotion: "불안",
  confidence: 0.25,
  included: true,
  reason: "included",
  elapsed_ms: 1,
  policy: "all_scores_v3",
  scores: {
    기쁨: 0.15,
    분노: 0.15,
    상처: 0.15,
    슬픔: 0.15,
    당황: 0.15,
    불안: 0.25,
  },
  gpt_emotion: "상처",
  judgment_status: "completed",
  mismatch: true,
  clarification_required: false,
  safety_priority: false,
  emotion_relevant: true,
  clarification_needed: false,
};
const receipt = (event = base) => ({
  phase: "done" as const,
  enabled: true,
  event,
});

test("emotional disagreement alone does not show a confirmation question", () => {
  assert.equal(isEmotionEvent(base), true);
  const header = replyEmotionDebugText(receipt(), true)!;
  assert.match(header, /불일치 · 감정 확인 불필요, 질문 생략/);
  assert.match(recentEmotionText(receipt()), /질문 생략/);
  assert.ok(!header.includes("확인 질문 예정"));
  assert.ok(header.includes("6감정 점수:"));
});

test("completed non-emotional judgment is valid with null label, not an inference failure", () => {
  const e = {
    ...base,
    gpt_emotion: null,
    emotion_relevant: false,
    clarification_needed: false,
    mismatch: null,
  };
  assert.equal(isEmotionEvent(e), true);
  const header = replyEmotionDebugText(receipt(e), true)!;
  assert.match(header, /감정 판단 대상 아님 · 감정 확인 질문 생략/);
  assert.ok(!header.includes("판단 실패"));
  assert.ok(!header.includes("GPT 독립 판단: null"));
  assert.match(header, /기쁨 0\.1500/);
});

test("v3 confirmation requires relevance, disagreement and need; urgent safety still suppresses it", () => {
  const e = {
    ...base,
    clarification_needed: true,
    clarification_required: true,
  };
  assert.equal(isEmotionEvent(e), true);
  assert.match(
    replyEmotionDebugText(receipt(e), true)!,
    /불일치 · 감정 확인 질문/,
  );
  assert.equal(
    isEmotionEvent({
      ...e,
      safety_priority: true,
      clarification_required: false,
    }),
    true,
  );
  assert.equal(isEmotionEvent({ ...e, safety_priority: true }), false);
});

for (const status of [
  "not_run",
  "timeout",
  "unavailable",
  "invalid_result",
] as const)
  test(`${status} carries unknown gates and cannot claim confirmation`, () => {
    const e = {
      ...base,
      gpt_emotion: null,
      judgment_status: status,
      mismatch: null,
      emotion_relevant: null,
      clarification_needed: null,
    };
    assert.equal(isEmotionEvent(e), true);
    assert.equal(isEmotionEvent({ ...e, emotion_relevant: false }), false);
    assert.match(replyEmotionDebugText(receipt(e), true)!, /미수행/);
  });

test("inconsistent question decisions are rejected rather than interpreted as booleans", () => {
  for (const patch of [
    { clarification_needed: "false" },
    { emotion_relevant: 0 },
    { clarification_needed: undefined },
    { emotion_relevant: false },
    { gpt_emotion: null },
    { clarification_required: true },
    {
      gpt_emotion: null,
      emotion_relevant: false,
      mismatch: null,
      clarification_needed: true,
    },
  ])
    assert.equal(isEmotionEvent({ ...base, ...patch }), false);
});

test("v2 compatibility preserves its old comparison contract without inventing relevance metadata", () => {
  const e = {
    ...base,
    policy: "all_scores_v2" as const,
    clarification_required: true,
  };
  delete e.emotion_relevant;
  delete e.clarification_needed;
  assert.equal(isEmotionEvent(e), true);
  assert.match(
    replyEmotionDebugText(receipt(e), true)!,
    /불일치 · 감정 확인 질문/,
  );
});
