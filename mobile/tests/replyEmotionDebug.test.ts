import assert from "node:assert/strict";
import test from "node:test";
import type { EmotionReferenceEvent } from "../src/services/api";
import type { RecentEmotion } from "../src/services/chatEmotion";
import { readChatStream } from "../src/services/chatStream";
import {
  rememberReplyEmotion,
  replyEmotionDebugText,
  type ReplyEmotions,
} from "../src/services/replyEmotionDebug";

const event: EmotionReferenceEvent = {
  type: "emotion_reference",
  session_id: "room",
  request_id: "request",
  enabled: true,
  threshold: 0.7,
  emotion: "불안",
  confidence: 0.82,
  included: true,
  reason: "included",
  elapsed_ms: 120,
};
const completed: RecentEmotion = { phase: "done", enabled: true, event };

test("ON reply header contains actual four-decimal model result and inclusion; OFF hides it", () => {
  assert.equal(
    replyEmotionDebugText(completed, true),
    "[디버깅] 감정: 불안 · 점수: 0.8200 · 참고 포함",
  );
  assert.equal(replyEmotionDebugText(completed, false), undefined);
  assert.equal(
    replyEmotionDebugText({ ...completed, enabled: false }, true),
    undefined,
  );
  assert.equal(replyEmotionDebugText(undefined, true), undefined);
  assert.equal(replyEmotionDebugText({ phase: "done" }, true), undefined);
});

test("0.6999 header preserves the score and does not claim inclusion; 0.7000 displays inclusion", () => {
  const below = {
    ...completed,
    event: {
      ...event,
      emotion: "상처",
      confidence: 0.6999,
      included: false,
      reason: "below_threshold",
    },
  };
  assert.equal(
    replyEmotionDebugText(below, true),
    "[디버깅] 감정: 상처 · 점수: 0.6999 · 기준 미달로 참고 생략",
  );
  assert.match(
    replyEmotionDebugText(
      { ...completed, event: { ...event, confidence: 0.7 } },
      true,
    )!,
    /0\.7000 · 참고 포함$/,
  );
});

for (const [reason, label] of [
  ["timeout", "분석 시간 초과"],
  ["unavailable", "감정 서버 사용 불가"],
  ["invalid_result", "분석 응답 오류"],
  ["too_short", "짧은 메시지"],
  ["mock_mode", "실제 감정 분석 미수행"],
  ["disabled", "분석 안 함"],
])
  test(`header explains ${reason} without inventing emotion or score`, () => {
    const text = replyEmotionDebugText(
      {
        ...completed,
        event: {
          ...event,
          emotion: null,
          confidence: null,
          included: false,
          reason,
        },
      },
      true,
    )!;
    assert.ok(text.includes(label));
    assert.ok(!text.includes("점수:"));
    assert.ok(!text.includes("감정: 불안"));
  });

test("pending and missing metadata are separate from successful results; failed GPT preserves actual analysis", () => {
  assert.match(
    replyEmotionDebugText({ phase: "pending", enabled: true }, true)!,
    /결과 대기 중/,
  );
  assert.match(
    replyEmotionDebugText({ phase: "done", enabled: true }, true)!,
    /처리 정보 미수신/,
  );
  assert.match(
    replyEmotionDebugText({ ...completed, phase: "pending" }, true)!,
    /답변 생성 중$/,
  );
  assert.match(
    replyEmotionDebugText({ ...completed, phase: "failed" }, true)!,
    /0\.8200 · 참고 포함 · 답변 실패$/,
  );
  assert.match(
    replyEmotionDebugText({ phase: "failed", enabled: true }, true)!,
    /정보 미수신 · 답변 실패$/,
  );
});

test("multiple completed replies retain their own results through reload and OFF/ON toggling", () => {
  const first = rememberReplyEmotion({}, 12, completed);
  const secondResult = {
    ...completed,
    event: {
      ...event,
      emotion: "상처",
      confidence: 0.64,
      included: false,
      reason: "below_threshold",
    },
  };
  const second = rememberReplyEmotion(first, 18, secondResult);
  assert.match(
    replyEmotionDebugText(second[12], true)!,
    /불안.*0\.8200.*참고 포함/,
  );
  assert.match(
    replyEmotionDebugText(second[18], true)!,
    /상처.*0\.6400.*기준 미달/,
  );
  assert.equal(first[18], undefined);
  assert.equal(replyEmotionDebugText(second[12], false), undefined);
  assert.equal(second[12], completed); // display toggle does not mutate the received result
  assert.equal(replyEmotionDebugText(second[19], true), undefined); // no guessing for history/greetings/artwork
  assert.deepEqual(
    rememberReplyEmotion(second, 22, { ...completed, enabled: false }),
    second,
  );
});

test("only confirmed done IDs can acquire labels; failed or pending attempts cannot label saved history", () => {
  for (const id of [-1, 0, NaN, 1.2])
    assert.deepEqual(rememberReplyEmotion({}, id, completed), {});
  assert.deepEqual(
    rememberReplyEmotion({}, 1, { ...completed, phase: "pending" }),
    {},
  );
  assert.deepEqual(
    rememberReplyEmotion({}, 1, { ...completed, phase: "failed" }),
    {},
  );
});

test("reused responses preserve known original result or explicitly show unknown history", () => {
  const reused = {
    ...completed,
    event: {
      ...event,
      reason: "reused_response",
      threshold: null,
      included: null,
      emotion: null,
      confidence: null,
    },
  };
  const cached = rememberReplyEmotion({}, 1, completed);
  assert.equal(rememberReplyEmotion(cached, 1, reused), cached);
  const unknown = rememberReplyEmotion({}, 1, reused);
  assert.equal(
    replyEmotionDebugText(unknown[1], true),
    "[디버깅] 기존 응답 재사용 · 감정 참고 이력 미확인",
  );
});

function reader(events: unknown[]) {
  const encoded = new TextEncoder().encode(
    events.map((e) => JSON.stringify(e)).join("\n"),
  );
  return new ReadableStream<Uint8Array>({
    start(c) {
      c.enqueue(encoded);
      c.close();
    },
  }).getReader();
}

test("NDJSON analysis event binds to the done reply ID while answer body stays unchanged", async () => {
  const body = "기다리는 동안 마음이 분주했겠어요.";
  const done = {
    type: "done",
    message: { id: 90, text: body, role: "assistant", created: 1 },
  };
  const serialized = JSON.stringify(done);
  let receipt: RecentEmotion = { phase: "pending", enabled: true };
  let id: number | undefined;
  await readChatStream(
    reader([event, { type: "delta", text: body }, done]),
    (e) => {
      if (e.type === "emotion_reference") receipt = { ...receipt, event: e };
      if (e.type === "done") id = e.message?.id;
    },
  );
  let cache: ReplyEmotions = {};
  if (id !== undefined)
    cache = rememberReplyEmotion(cache, id, { ...receipt, phase: "done" });
  assert.deepEqual(Object.keys(cache), ["90"]);
  assert.equal(
    replyEmotionDebugText(cache[90], true),
    "[디버깅] 감정: 불안 · 점수: 0.8200 · 참고 포함",
  );
  assert.equal(JSON.stringify(done), serialized);
  assert.ok(!done.message.text.includes("디버깅"));
});

test("analysis event without done still rejects, and retry result replaces the transient failed attempt", async () => {
  await assert.rejects(
    readChatStream(reader([event]), () => {}),
    /연결이 끊겼습니다/,
  );
  const failed = { ...completed, phase: "failed" as const };
  assert.match(replyEmotionDebugText(failed, true)!, /답변 실패$/);
  const retry = {
    ...completed,
    event: {
      ...event,
      reason: "timeout",
      emotion: null,
      confidence: null,
      included: false,
    },
  };
  const cache = rememberReplyEmotion({}, 91, retry);
  assert.ok(!replyEmotionDebugText(cache[91], true)!.includes("불안"));
});
