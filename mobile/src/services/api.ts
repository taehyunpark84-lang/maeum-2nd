import { fetch as streamingFetch } from "expo/fetch";
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";
import type { PlaceId } from "../types";
import { readChatStream } from "./chatStream";
import { STORAGE_PREFIX } from "../config/environment";
import { clientHeaders } from "../config/clientVersion";
import { notifyLogout } from "./authEvents";

// 주소만 공개 설정입니다. OpenAI 키는 backend/.env에서만 읽습니다.
export const API_URL = (
  process.env.EXPO_PUBLIC_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");
export type Gender = "male" | "female";
export type Account = {
  id: string;
  username?: string;
  email?: string | null;
  nickname: string;
  consents?: Record<string, boolean>;
  consent_required?: boolean;
  ai_mode: string;
  gender: Gender;
  show_history: boolean;
  chat_emotion_reference_enabled?: boolean;
};
export type OnlineSession = { id: string; place_id: PlaceId; created: number };
// 서버의 채팅 감정 판단 결과(70% 기준 흐름). model(점수)은 1위 점수가 기준 이상일 때만 옵니다.
export type EmotionInfo = {
  message_id: number;
  status:
    | "uncertain"
    | "agreed"
    | "asked"
    | "answer"
    | "disagree"
    | "gpt_unclear"
    | "no_model"
    | "user_confirmed"
    | "user_denied"
    | "no_answer";
  final: string | null; // "분노" 또는 "당황,분노"
  finals?: ChatEmotionName[];
  asked: ChatEmotionName | null;
  model?: {
    emotion: ChatEmotionName;
    confidence: number;
    percent: number;
    scores: Record<ChatEmotionName, number>;
    top2?: ChatEmotionName | null;
    // 한 채팅 안의 문장을 하나씩 따로 분류한 결과(문장이 2개 이상일 때)
    parts?: { text: string; emotion: ChatEmotionName; percent: number }[];
  };
  gpt?: string | null; // "분노" 또는 "당황,분노"
};
export type OnlineMessage = {
  place_id?: PlaceId;
  artwork?: Artwork | null;
  emotion?: EmotionInfo | null;
  id: number;
  role: "user" | "assistant";
  text: string;
  created: number;
};
export type GenerationJob = {
  replaces_diary_id?: string | null;
  id: string;
  session_id: string;
  status: string;
  stage: string;
  error: string;
  attempts: number;
  created: number;
};
export type Artwork = {
  id: string;
  job_id: string;
  title: string;
  poem: string;
  interpretation: string;
  created: number;
};
export type Metric = {
  kind: string;
  model: string;
  seconds: number;
  first_token_seconds: number | null;
  usage: Record<string, unknown>;
  settings: Record<string, unknown>;
};

const TOKEN_KEY = `${STORAGE_PREFIX}.api.token`;
let token = "";
export const authHeaders = (): Record<string, string> =>
  clientHeaders(token);
export async function restoreToken() {
  // 웹 미리보기에서는 메모리만 사용합니다. 네이티브에서는 OS 보안 저장소를 사용합니다.
  token =
    Platform.OS === "web"
      ? ""
      : (await SecureStore.getItemAsync(TOKEN_KEY)) || "";
  return !!token;
}
export async function saveToken(value: string) {
  if (Platform.OS !== "web") {
    if (value) await SecureStore.setItemAsync(TOKEN_KEY, value);
    else await SecureStore.deleteItemAsync(TOKEN_KEY);
  }
  token = value;
  if (!value) notifyLogout();
}
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(
    () => controller.abort(),
    path.endsWith("/preview") ? 180000 : 20000,
  );
  try {
    const response = await fetch(`${API_URL}${path}`, {
      method,
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    // 서버 내부 오류(500)나 터널 오류 페이지는 JSON이 아니라 글자/HTML로 옵니다.
    const raw = await response.text();
    let result: { detail?: unknown } | null = null;
    try {
      result = raw ? JSON.parse(raw) : {};
    } catch {
      result = null;
    }
    if (!response.ok)
      throw new ApiError(
        response.status,
        typeof result?.detail === "string"
          ? result.detail
          : response.status >= 500
            ? "서버에 문제가 생겼어요. 잠시 후 다시 시도해 주세요."
            : "입력값을 확인해 주세요.",
      );
    if (result === null)
      throw new ApiError(
        response.status,
        "서버 응답을 읽지 못했어요. 서버 주소와 연결을 확인해 주세요.",
      );
    return result as T;
  } finally {
    clearTimeout(timeout);
  }
}
export function requestId() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}
export type ChatEmotionName =
  | "기쁨"
  | "분노"
  | "상처"
  | "슬픔"
  | "당황"
  | "불안";
export type EmotionReferenceEvent = {
  type: "emotion_reference";
  request_id: string;
  session_id: string;
  attempt_id?: string;
  enabled: boolean;
  threshold: number | null;
  emotion: string | null;
  confidence: number | null;
  included: boolean | null;
  reason: string;
  elapsed_ms: number;
  policy?: "all_scores_v2" | "all_scores_v3";
  scores?: Record<ChatEmotionName, number> | null;
  gpt_emotion?: ChatEmotionName | null;
  judgment_status?:
    | "not_run"
    | "completed"
    | "timeout"
    | "unavailable"
    | "invalid_result";
  mismatch?: boolean | null;
  clarification_required?: boolean;
  safety_priority?: boolean;
  emotion_relevant?: boolean | null;
  clarification_needed?: boolean | null;
};
export type ChatEvent =
  | EmotionReferenceEvent
  | { type: "emotion"; emotion?: EmotionInfo | null }
  | {
      type: "delta" | "stage" | "error" | "done";
      text?: string;
      message?: OnlineMessage;
    };
export async function streamChat(
  sessionId: string,
  text: string,
  id: string,
  onEvent: (event: ChatEvent) => void,
  emotionEnabled?: boolean,
) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 150000);
  try {
    const response = await streamingFetch(
      `${API_URL}/sessions/${sessionId}/chat`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({
          text,
          request_id: id,
          chat_emotion_reference_enabled: emotionEnabled,
        }),
        signal: controller.signal,
      },
    );
    if (!response.ok) {
      const error = await response.json().catch(() => null);
      throw new ApiError(
        response.status,
        typeof error?.detail === "string"
          ? error.detail
          : response.status >= 500
            ? "서버에 문제가 생겼어요. 잠시 후 다시 시도해 주세요."
            : "채팅 요청에 실패했습니다.",
      );
    }
    const reader = response.body?.getReader();
    if (!reader) throw new Error("스트리밍을 시작할 수 없습니다.");
    await readChatStream(reader, onEvent);
  } finally {
    clearTimeout(timeout);
    controller.abort();
  }
}
