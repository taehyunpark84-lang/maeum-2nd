import {
  allEmotionScoresText,
  emotionComparisonText,
  type RecentEmotion,
} from "./chatEmotion";

// Screen-only metadata, kept separately from saved messages and GPT input.
export type ReplyEmotions = Record<number, RecentEmotion>;

export function rememberReplyEmotion(
  cache: ReplyEmotions,
  messageId: number,
  result: RecentEmotion,
): ReplyEmotions {
  if (
    !Number.isSafeInteger(messageId) ||
    messageId < 1 ||
    result.phase !== "done" ||
    result.enabled !== true
  )
    return cache;
  // Replaying a completed response does not replace known original metadata.
  if (result.event?.reason === "reused_response" && cache[messageId])
    return cache;
  return { ...cache, [messageId]: result };
}

export function replyEmotionDebugText(
  result: RecentEmotion | undefined | null,
  visible: boolean,
): string | undefined {
  if (!visible || result?.enabled !== true) return undefined;
  const e = result.event;
  if (!e) {
    return `[디버깅] ${result.phase === "pending" ? "감정 분석 결과 대기 중" : "감정 처리 정보 미수신"}${result.phase === "failed" ? " · 답변 실패" : ""}`;
  }
  const score =
    e.emotion && e.confidence !== null
      ? `감정: ${e.emotion} · 점수: ${e.confidence.toFixed(4)} · `
      : "";
  const reasons: Record<string, string> = {
    included: "참고 포함",
    below_threshold: "기준 미달로 참고 생략",
    too_short: "짧은 메시지 · 분석 생략",
    timeout: "분석 시간 초과 · 참고 생략",
    unavailable: "감정 서버 사용 불가 · 참고 생략",
    invalid_result: "분석 응답 오류 · 참고 생략",
    mock_mode: "시연 모드 · 실제 감정 분석 미수행",
    disabled: "감정 참고 OFF · 분석 안 함",
    reused_response: "기존 응답 재사용 · 감정 참고 이력 미확인",
  };
  const status =
    result.phase === "pending"
      ? " · 답변 생성 중"
      : result.phase === "failed"
        ? " · 답변 실패"
        : "";
  return [
    `[디버깅] ${score}${reasons[e.reason] ?? "감정 처리 정보 미확인"}${status}`,
    allEmotionScoresText(e),
    emotionComparisonText(e, result.phase),
  ]
    .filter(Boolean)
    .join("\n");
}
