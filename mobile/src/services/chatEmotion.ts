import type { EmotionReferenceEvent } from "./api";
export type RecentEmotion = {
  phase: "pending" | "done" | "failed";
  enabled?: boolean;
  event?: EmotionReferenceEvent;
};
const reasons: Record<string, string> = {
  disabled: "기존 방식 · 분석 안 함",
  too_short: "짧은 메시지 · 분석 생략",
  below_threshold: "기준 미달",
  timeout: "분석 시간 초과",
  unavailable: "감정 서버 사용 불가",
  invalid_result: "분석 응답 오류",
  mock_mode: "시연 모드 · 실제 감정 분석 미수행",
  included: "참고 포함 답변 완료",
  reused_response: "기존 응답 재사용 · 감정 참고 이력 미확인",
};
export function isEmotionEvent(raw: unknown): raw is EmotionReferenceEvent {
  if (!raw || typeof raw !== "object") return false;
  const e = raw as EmotionReferenceEvent;
  return (
    e.type === "emotion_reference" &&
    typeof e.request_id === "string" &&
    typeof e.session_id === "string" &&
    typeof e.enabled === "boolean" &&
    (e.included === null || typeof e.included === "boolean") &&
    (e.emotion === null ||
      ["기쁨", "분노", "상처", "슬픔", "당황", "불안"].includes(e.emotion)) &&
    (e.confidence === null ||
      (typeof e.confidence === "number" &&
        Number.isFinite(e.confidence) &&
        e.confidence >= 0 &&
        e.confidence <= 1)) &&
    (e.threshold === null ||
      (typeof e.threshold === "number" &&
        Number.isFinite(e.threshold) &&
        e.threshold >= 0 &&
        e.threshold <= 1)) &&
    typeof e.elapsed_ms === "number" &&
    Number.isFinite(e.elapsed_ms) &&
    e.elapsed_ms >= 0 &&
    typeof e.reason === "string" &&
    Object.hasOwn(reasons, e.reason) &&
    validComparison(e)
  );
}
export function recentEmotionText(recent: RecentEmotion | null) {
  if (!recent) return "이 화면에서 확인된 최근 처리 없음";
  if (recent.phase === "pending") return "최근 요청 결과: 처리 중";
  const e = recent.event;
  if (!e)
    return `최근 요청 결과: 처리 정보 미수신${recent.phase === "failed" ? " · 답변 실패" : ""}`;
  const score =
    e.emotion && e.confidence !== null
      ? `${e.emotion} ${e.confidence.toFixed(4)} · `
      : "";
  if (recent.phase === "failed")
    return [
      `최근 요청 결과: ${score}${e.included ? "감정 참고 준비됨" : "감정 참고 없이 처리"} · 답변 실패`,
      allEmotionScoresText(e),
      emotionComparisonText(e, recent.phase),
    ]
      .filter(Boolean)
      .join("\n");
  const suffix = [
    "timeout",
    "unavailable",
    "invalid_result",
    "too_short",
  ].includes(e.reason)
    ? " · 감정 참고 없이 답변 완료"
    : "";
  return [
    `최근 요청 결과: ${score}${reasons[e.reason]}${suffix}`,
    allEmotionScoresText(e),
    emotionComparisonText(e, recent.phase),
  ]
    .filter(Boolean)
    .join("\n");
}

const emotionNames = ["기쁨", "분노", "상처", "슬픔", "당황", "불안"] as const;
function validComparison(e: EmotionReferenceEvent) {
  if (e.policy === undefined) return true; // existing server protocol
  if (
    !["all_scores_v2", "all_scores_v3"].includes(e.policy) ||
    e.threshold !== null ||
    typeof e.safety_priority !== "boolean" ||
    typeof e.clarification_required !== "boolean" ||
    ![
      "not_run",
      "completed",
      "timeout",
      "unavailable",
      "invalid_result",
    ].includes(e.judgment_status ?? "")
  )
    return false;
  if (e.gpt_emotion !== null && !emotionNames.includes(e.gpt_emotion!))
    return false;
  if (e.policy === "all_scores_v3") {
    if (e.judgment_status === "completed") {
      if (
        typeof e.emotion_relevant !== "boolean" ||
        typeof e.clarification_needed !== "boolean" ||
        e.emotion_relevant !== (e.gpt_emotion !== null) ||
        (e.clarification_needed && !e.emotion_relevant)
      )
        return false;
    } else if (
      e.gpt_emotion !== null ||
      e.emotion_relevant !== null ||
      e.clarification_needed !== null
    )
      return false;
  } else if ((e.judgment_status === "completed") !== (e.gpt_emotion !== null))
    return false;
  if ((e.reason === "included") !== (e.included === true)) return false;
  if (e.scores !== null) {
    if (e.included !== true) return false;
    if (
      !e.scores ||
      typeof e.scores !== "object" ||
      Object.keys(e.scores).length !== 6
    )
      return false;
    const values = emotionNames.map((name) => e.scores![name]);
    if (
      values.some(
        (v) => typeof v !== "number" || !Number.isFinite(v) || v < 0 || v > 1,
      ) ||
      Math.abs(values.reduce((sum, v) => sum + v, 0) - 1) > 0.001 + 1e-12 ||
      !e.emotion ||
      e.confidence !== e.scores[e.emotion as (typeof emotionNames)[number]] ||
      e.confidence !== Math.max(...values)
    )
      return false;
  } else if (e.emotion !== null || e.confidence !== null || e.included === true)
    return false;
  const mismatch =
    e.scores && e.gpt_emotion ? e.emotion !== e.gpt_emotion : null;
  return (
    e.mismatch === mismatch &&
    e.clarification_required ===
      (mismatch === true &&
        !e.safety_priority &&
        (e.policy === "all_scores_v2" ||
          (e.emotion_relevant === true && e.clarification_needed === true)))
  );
}

export function allEmotionScoresText(e: EmotionReferenceEvent) {
  if (!["all_scores_v2", "all_scores_v3"].includes(e.policy ?? "") || !e.scores)
    return "";
  return (
    "6감정 점수: " +
    emotionNames
      .map((name) => `${name} ${e.scores![name].toFixed(4)}`)
      .join(" · ")
  );
}

export function emotionComparisonText(
  e: EmotionReferenceEvent,
  phase: RecentEmotion["phase"],
) {
  if (
    !["all_scores_v2", "all_scores_v3"].includes(e.policy ?? "") ||
    e.reason === "reused_response"
  )
    return "";
  if (e.judgment_status !== "completed") {
    const status = {
      not_run: "미수행",
      timeout: "시간 초과",
      unavailable: "실패",
      invalid_result: "응답 오류",
    }[e.judgment_status ?? "not_run"];
    return `GPT 독립 판단 ${status} · 감정 비교 미수행`;
  }
  if (e.policy === "all_scores_v3" && e.emotion_relevant === false) {
    return "GPT 독립 판단: 감정 판단 대상 아님 · 감정 확인 질문 생략";
  }
  const comparison =
    e.mismatch === null
      ? "감정 비교 미수행"
      : !e.mismatch
        ? "대표 감정 일치"
        : e.safety_priority
          ? "불일치 · 안전 대응 우선, 감정 확인 질문 생략"
          : !e.clarification_required
            ? "불일치 · 감정 확인 불필요, 질문 생략"
            : phase === "pending"
              ? "불일치 · 확인 질문 예정"
              : phase === "failed"
                ? "불일치 · 확인 질문 준비됨, 답변 실패"
                : "불일치 · 감정 확인 질문";
  return `GPT 독립 판단: ${e.gpt_emotion} · ${comparison}`;
}
